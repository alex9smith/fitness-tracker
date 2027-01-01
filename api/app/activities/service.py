"""Every read and write of activities goes through here. Each function only touches the given user's activities."""

import math
import uuid
from datetime import UTC, datetime, timedelta
from itertools import groupby

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity, ActivityFile, ActivityStreams
from app.activities.schemas import (
    ActivityChanges,
    ActivityPage,
    ActivityPath,
    ActivityRecording,
    ActivitySummary,
    ManualActivityChanges,
    MonthTotal,
    NewActivity,
    SportTotal,
)
from app.activities.zones import find_zones
from app.equipment import service as equipment
from app.garmin.models import SkippedGarminActivity
from app.path import decode, encode, simplify
from app.routes import service as routes
from app.sports import SPORTS
from app.users.models import User
from app.users.service import timezone_of

PAGE_SIZE = 30
# More than this many points makes no difference on a screen.
RECORDING_POINTS = 2000
# In metres. Closer than the usual, because the activity has nothing else to draw its map with.
ROUTE_TOLERANCE = 2
RECORDED = ["time", "latitude", "longitude", "distance", "speed", "elevation", "heart_rate"]


class ActivityNotFound(Exception):
    pass


class ActivityOverlaps(Exception):
    def __init__(self, activity: Activity) -> None:
        super().__init__(activity.name)
        self.activity = activity


def default_name(local_start: datetime, sport: str, indoor: bool) -> str:
    noun = SPORTS[sport].noun
    if indoor:
        return f"Indoor {noun}"
    if 5 <= local_start.hour < 12:
        return f"Morning {noun}"
    if 12 <= local_start.hour < 17:
        return f"Afternoon {noun}"
    if 17 <= local_start.hour < 22:
        return f"Evening {noun}"
    return f"Night {noun}"


async def get_activity(session: AsyncSession, user: User, activity_id: uuid.UUID) -> Activity:
    activity = await session.scalar(select(Activity).where(Activity.user_id == user.id, Activity.id == activity_id))
    if activity is None:
        raise ActivityNotFound
    return activity


def matching(user: User, sport: str | None, indoor: bool | None) -> list:
    conditions = [Activity.user_id == user.id]
    if sport is not None:
        conditions.append(Activity.sport == sport)
    if indoor is not None:
        conditions.append(Activity.indoor == indoor)
    return conditions


async def get_sports(session: AsyncSession, user: User) -> list[str]:
    """The sports that the user has done, starting with the latest."""
    query = select(Activity.sport).where(Activity.user_id == user.id, Activity.sport.in_(SPORTS))
    return list(await session.scalars(query.group_by(Activity.sport).order_by(func.max(Activity.local_start).desc())))


async def list_activities(
    session: AsyncSession,
    user: User,
    sport: str | None = None,
    indoor: bool | None = None,
    before: uuid.UUID | None = None,
) -> ActivityPage:
    """Newest first."""
    query = select(Activity).where(*matching(user, sport, indoor))
    if before is not None:
        last = await get_activity(session, user, before)
        query = query.where(tuple_(Activity.local_start, Activity.id) < (last.local_start, last.id))
    query = query.order_by(Activity.local_start.desc(), Activity.id.desc()).limit(PAGE_SIZE + 1)
    activities = (await session.scalars(query)).all()
    page = [ActivitySummary.model_validate(activity) for activity in activities[:PAGE_SIZE]]
    return ActivityPage(activities=page, next=page[-1].id if len(activities) > PAGE_SIZE else None)


async def get_month_totals(
    session: AsyncSession, user: User, sport: str | None = None, indoor: bool | None = None
) -> list[MonthTotal]:
    month = func.date_trunc("month", Activity.local_start)
    query = (
        select(
            month.label("month"),
            Activity.sport,
            func.count().label("activities"),
            func.coalesce(func.sum(Activity.distance), 0).label("distance"),
            func.sum(Activity.moving_time).label("moving_time"),
        )
        .where(*matching(user, sport, indoor))
        .group_by(month, Activity.sport)
        .order_by(month.desc(), Activity.sport)
    )
    return [
        MonthTotal(month=start, sports=[SportTotal.model_validate(row, from_attributes=True) for row in rows])
        for start, rows in groupby(await session.execute(query), key=lambda row: row.month)
    ]


async def get_paths(session: AsyncSession, user: User) -> list[ActivityPath]:
    """Newest first, without the activities that have no route."""
    query = select(Activity.sport, Activity.local_start, Activity.path).where(
        Activity.user_id == user.id, Activity.path.is_not(None)
    )
    rows = await session.execute(query.order_by(Activity.local_start.desc()))
    return [ActivityPath.model_validate(row, from_attributes=True) for row in rows]


async def find_overlap(session: AsyncSession, user: User, start: datetime, seconds: int) -> Activity | None:
    return await session.scalar(
        select(Activity)
        .where(
            Activity.user_id == user.id,
            Activity.started_at < start + timedelta(seconds=seconds),
            Activity.started_at + func.make_interval(0, 0, 0, 0, 0, 0, Activity.duration) > start,
        )
        .order_by(Activity.started_at)
        .limit(1)
    )


def average_speed(distance: float | None, moving_time: int) -> float | None:
    return distance / moving_time if distance else None


async def follow_route(session: AsyncSession, user: User, activity: Activity, route_id: uuid.UUID | None) -> None:
    activity.route_id = route_id
    activity.path = activity.thumbnail = None
    if route_id:
        # This also makes sure that it's the user's own.
        route = await routes.get_route(session, user, route_id)
        activity.path = encode(simplify([point[:2] for leg in route.legs for point in leg], ROUTE_TOLERANCE))
        activity.thumbnail = route.thumbnail


async def add_manual_activity(session: AsyncSession, user: User, new: NewActivity) -> Activity:
    started_at = new.local_start.replace(tzinfo=timezone_of(user)).astimezone(UTC)
    if not new.allow_overlap:
        overlap = await find_overlap(session, user, started_at, new.moving_time)
        if overlap:
            raise ActivityOverlaps(overlap)
    values = new.model_dump(exclude={"allow_overlap", "name", "route_id"})
    activity = Activity(
        **values,
        user_id=user.id,
        source="manual",
        equipment_id=await equipment.find_default(session, user, new.sport, new.indoor),
        name=new.name or default_name(new.local_start, new.sport, new.indoor),
        started_at=started_at,
        duration=new.moving_time,
        average_speed=average_speed(new.distance, new.moving_time),
    )
    await follow_route(session, user, activity, new.route_id)
    session.add(activity)
    await session.commit()
    return activity


async def change_activity(session: AsyncSession, user: User, activity: Activity, changes: ActivityChanges) -> Activity:
    old_start = activity.local_start
    values = changes.model_dump(exclude_unset=True)
    if equipment_id := values.get("equipment_id", activity.equipment_id):
        # This also makes sure that it's the user's own.
        item = await equipment.get_item(session, user, equipment_id)
        if item.kind != SPORTS[values.get("sport", activity.sport)].equipment:
            values["equipment_id"] = None
    # Only when it's different, because the route may have changed since.
    if "route_id" in values and values.pop("route_id") != activity.route_id:
        await follow_route(session, user, activity, changes.route_id)
    for name, value in values.items():
        setattr(activity, name, value)
    if isinstance(changes, ManualActivityChanges):
        # Only when it's different, because the user may have changed timezone since they added the activity.
        if activity.local_start != old_start:
            activity.started_at = activity.local_start.replace(tzinfo=timezone_of(user)).astimezone(UTC)
        activity.duration = activity.moving_time
        activity.average_speed = average_speed(activity.distance, activity.moving_time)
    await session.commit()
    return activity


async def delete_activity(session: AsyncSession, user: User, activity_id: uuid.UUID) -> None:
    activity = await get_activity(session, user, activity_id)
    if activity.garmin_id:
        # Otherwise the next sync would bring it back.
        skipped = insert(SkippedGarminActivity).values(user_id=user.id, garmin_id=activity.garmin_id)
        await session.execute(skipped.on_conflict_do_nothing())
    await session.delete(activity)
    await session.commit()


async def get_recording(session: AsyncSession, user: User, activity_id: uuid.UUID) -> ActivityRecording:
    activity = await get_activity(session, user, activity_id)
    streams = await session.get(ActivityStreams, activity.id)
    if streams is None:
        path = await session.scalar(select(Activity.path).where(Activity.id == activity.id))
        if not path:
            return ActivityRecording(time=[])
        latitude, longitude = zip(*decode(path), strict=True)
        return ActivityRecording(time=[], latitude=latitude, longitude=longitude)
    zones = find_zones(streams.time, streams.heart_rate, user.max_heart_rate)
    step = math.ceil(len(streams.time) / RECORDING_POINTS)
    values = {name: (getattr(streams, name) or [])[::step] for name in RECORDED}
    # A sensor that only worked for a moment can be left with nothing.
    kept = {name: items for name, items in values.items() if any(item is not None for item in items)}
    return ActivityRecording(**{"time": [], **kept}, zones=zones)


async def get_file(session: AsyncSession, user: User, activity_id: uuid.UUID) -> bytes:
    activity = await get_activity(session, user, activity_id)
    content = await session.scalar(select(ActivityFile.content).where(ActivityFile.activity_id == activity.id))
    if content is None:
        raise ActivityNotFound
    return content
