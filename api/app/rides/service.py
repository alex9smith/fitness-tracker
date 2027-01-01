"""Every read and write of rides goes through here. Each function only touches the given user's rides."""

import math
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.bikes import service as bikes
from app.garmin.models import SkippedGarminRide
from app.rides.models import Ride, RideFile, RideStreams
from app.rides.schemas import (
    ManualRideChanges,
    MonthTotal,
    NewRide,
    RideChanges,
    RidePage,
    RidePath,
    RideRecording,
    RideSummary,
)
from app.rides.zones import find_zones
from app.users.models import User
from app.users.service import timezone_of

PAGE_SIZE = 30
# More than this many points makes no difference on a screen.
RECORDING_POINTS = 2000
RECORDED = ["time", "latitude", "longitude", "distance", "speed", "elevation", "heart_rate"]


class RideNotFound(Exception):
    pass


class RideOverlaps(Exception):
    def __init__(self, ride: Ride) -> None:
        super().__init__(ride.name)
        self.ride = ride


def default_name(local_start: datetime, indoor: bool) -> str:
    if indoor:
        return "Indoor ride"
    if 5 <= local_start.hour < 12:
        return "Morning ride"
    if 12 <= local_start.hour < 17:
        return "Afternoon ride"
    if 17 <= local_start.hour < 22:
        return "Evening ride"
    return "Night ride"


async def get_ride(session: AsyncSession, user: User, ride_id: uuid.UUID) -> Ride:
    ride = await session.scalar(select(Ride).where(Ride.user_id == user.id, Ride.id == ride_id))
    if ride is None:
        raise RideNotFound
    return ride


async def list_rides(
    session: AsyncSession, user: User, indoor: bool | None = None, before: uuid.UUID | None = None
) -> RidePage:
    """Newest first."""
    query = select(Ride).where(Ride.user_id == user.id)
    if indoor is not None:
        query = query.where(Ride.indoor == indoor)
    if before is not None:
        last = await get_ride(session, user, before)
        query = query.where(tuple_(Ride.local_start, Ride.id) < (last.local_start, last.id))
    query = query.order_by(Ride.local_start.desc(), Ride.id.desc()).limit(PAGE_SIZE + 1)
    rides = (await session.scalars(query)).all()
    page = [RideSummary.model_validate(ride) for ride in rides[:PAGE_SIZE]]
    return RidePage(rides=page, next=page[-1].id if len(rides) > PAGE_SIZE else None)


async def get_month_totals(session: AsyncSession, user: User, indoor: bool | None = None) -> list[MonthTotal]:
    month = func.date_trunc("month", Ride.local_start)
    query = select(
        month.label("month"),
        func.count().label("rides"),
        func.coalesce(func.sum(Ride.distance), 0).label("distance"),
        func.sum(Ride.moving_time).label("moving_time"),
    ).where(Ride.user_id == user.id)
    if indoor is not None:
        query = query.where(Ride.indoor == indoor)
    rows = await session.execute(query.group_by(month).order_by(month.desc()))
    return [MonthTotal.model_validate(row, from_attributes=True) for row in rows]


async def get_paths(session: AsyncSession, user: User) -> list[RidePath]:
    """Newest first, without the rides that have no route."""
    query = select(Ride.local_start, Ride.path).where(Ride.user_id == user.id, Ride.path.is_not(None))
    rows = await session.execute(query.order_by(Ride.local_start.desc()))
    return [RidePath.model_validate(row, from_attributes=True) for row in rows]


async def find_overlap(session: AsyncSession, user: User, start: datetime, seconds: int) -> Ride | None:
    return await session.scalar(
        select(Ride)
        .where(
            Ride.user_id == user.id,
            Ride.started_at < start + timedelta(seconds=seconds),
            Ride.started_at + func.make_interval(0, 0, 0, 0, 0, 0, Ride.duration) > start,
        )
        .order_by(Ride.started_at)
        .limit(1)
    )


def average_speed(distance: float | None, moving_time: int) -> float | None:
    return distance / moving_time if distance else None


async def add_manual_ride(session: AsyncSession, user: User, new: NewRide) -> Ride:
    started_at = new.local_start.replace(tzinfo=timezone_of(user)).astimezone(UTC)
    if not new.allow_overlap:
        overlap = await find_overlap(session, user, started_at, new.moving_time)
        if overlap:
            raise RideOverlaps(overlap)
    values = new.model_dump(exclude={"allow_overlap", "name"})
    ride = Ride(
        **values,
        user_id=user.id,
        source="manual",
        bike_id=await bikes.find_default(session, user, new.indoor),
        name=new.name or default_name(new.local_start, new.indoor),
        started_at=started_at,
        duration=new.moving_time,
        average_speed=average_speed(new.distance, new.moving_time),
    )
    session.add(ride)
    await session.commit()
    return ride


async def change_ride(session: AsyncSession, user: User, ride: Ride, changes: RideChanges) -> Ride:
    if changes.bike_id:
        # Makes sure that it's the user's own.
        await bikes.get_bike(session, user, changes.bike_id)
    old_start = ride.local_start
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(ride, name, value)
    if isinstance(changes, ManualRideChanges):
        # Only when it's different, because the user may have changed timezone since they added the ride.
        if ride.local_start != old_start:
            ride.started_at = ride.local_start.replace(tzinfo=timezone_of(user)).astimezone(UTC)
        ride.duration = ride.moving_time
        ride.average_speed = average_speed(ride.distance, ride.moving_time)
    await session.commit()
    return ride


async def delete_ride(session: AsyncSession, user: User, ride_id: uuid.UUID) -> None:
    ride = await get_ride(session, user, ride_id)
    if ride.garmin_id:
        # Otherwise the next sync would bring it back.
        skipped = insert(SkippedGarminRide).values(user_id=user.id, garmin_id=ride.garmin_id)
        await session.execute(skipped.on_conflict_do_nothing())
    await session.delete(ride)
    await session.commit()


async def get_recording(session: AsyncSession, user: User, ride_id: uuid.UUID) -> RideRecording:
    ride = await get_ride(session, user, ride_id)
    streams = await session.get(RideStreams, ride.id)
    if streams is None:
        return RideRecording(time=[])
    zones = find_zones(streams.time, streams.heart_rate, user.max_heart_rate)
    step = math.ceil(len(streams.time) / RECORDING_POINTS)
    values = {name: (getattr(streams, name) or [])[::step] for name in RECORDED}
    # A sensor that only worked for a moment can be left with nothing.
    kept = {name: items for name, items in values.items() if any(item is not None for item in items)}
    return RideRecording(**{"time": [], **kept}, zones=zones)


async def get_file(session: AsyncSession, user: User, ride_id: uuid.UUID) -> bytes:
    ride = await get_ride(session, user, ride_id)
    content = await session.scalar(select(RideFile.content).where(RideFile.ride_id == ride.id))
    if content is None:
        raise RideNotFound
    return content
