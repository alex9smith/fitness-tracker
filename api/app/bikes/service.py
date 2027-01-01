"""Every read and write of bikes goes through here. Each function only touches the given user's bikes."""

import uuid

from sqlalchemy import Date, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity
from app.bikes.models import Bike, BikePart
from app.bikes.schemas import BikeChanges, BikeResponse, Bikes, NewBike, NewPart, PartChanges, PartResponse
from app.sports import SPORTS
from app.users.models import User


class BikeNotFound(Exception):
    pass


async def get_bikes(session: AsyncSession, user: User) -> Bikes:
    rows = await session.execute(
        select(Bike, func.count(Activity.id), func.coalesce(func.sum(Activity.distance), 0))
        .outerjoin(Activity, Activity.bike_id == Bike.id)
        .where(Bike.user_id == user.id)
        .group_by(Bike.id)
        .order_by(Bike.created_at, Bike.id)
    )
    bikes = {
        bike.id: BikeResponse(
            id=bike.id,
            name=bike.name,
            is_default=bike.is_default,
            distance_before=bike.distance_before,
            distance=bike.distance_before + distance,
            rides=rides,
            parts=[],
        )
        for bike, rides, distance in rows
    }
    parts = await session.execute(
        select(BikePart, func.coalesce(func.sum(Activity.distance), 0))
        .join(Bike, Bike.id == BikePart.bike_id)
        .outerjoin(Activity, (Activity.bike_id == Bike.id) & (cast(Activity.local_start, Date) >= BikePart.since))
        .where(Bike.user_id == user.id)
        .group_by(BikePart.id)
        .order_by(BikePart.created_at, BikePart.id)
    )
    for part, distance in parts:
        response = PartResponse(id=part.id, name=part.name, since=part.since, every=part.every, distance=distance)
        bikes[part.bike_id].parts.append(response)
    without = select(func.count()).select_from(Activity).where(*without_bike(user))
    return Bikes(bikes=list(bikes.values()), rides_without_bike=await session.scalar(without))


def without_bike(user: User) -> list:
    sports = [name for name, sport in SPORTS.items() if sport.uses_bike]
    return [
        Activity.user_id == user.id,
        Activity.sport.in_(sports),
        Activity.bike_id.is_(None),
        Activity.indoor.is_(False),
    ]


async def get_bike(session: AsyncSession, user: User, bike_id: uuid.UUID) -> Bike:
    bike = await session.scalar(select(Bike).where(Bike.user_id == user.id, Bike.id == bike_id))
    if bike is None:
        raise BikeNotFound
    return bike


async def find_default(session: AsyncSession, user: User, sport: str, indoor: bool) -> uuid.UUID | None:
    """The bike for a new ride. Indoor ones are often on a bike that stays there."""
    if indoor or not SPORTS[sport].uses_bike:
        return None
    return await session.scalar(select(Bike.id).where(Bike.user_id == user.id, Bike.is_default))


async def add_bike(session: AsyncSession, user: User, new: NewBike) -> None:
    """The first bike gets new rides, until the user chooses another."""
    # Two bikes added at once would both be first.
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    is_first = await session.scalar(select(Bike.id).where(Bike.user_id == user.id).limit(1)) is None
    session.add(Bike(**new.model_dump(), user_id=user.id, is_default=is_first))
    await session.commit()


async def change_bike(session: AsyncSession, user: User, bike_id: uuid.UUID, changes: BikeChanges) -> None:
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    bike = await get_bike(session, user, bike_id)
    if changes.is_default:
        await session.execute(update(Bike).where(Bike.user_id == user.id, Bike.id != bike.id).values(is_default=False))
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(bike, name, value)
    await session.commit()


async def delete_bike(session: AsyncSession, user: User, bike_id: uuid.UUID) -> None:
    """Its rides stay, without a bike."""
    await session.delete(await get_bike(session, user, bike_id))
    await session.commit()


async def add_rides(session: AsyncSession, user: User, bike_id: uuid.UUID) -> None:
    """Gives the bike every outdoor ride that has none."""
    bike = await get_bike(session, user, bike_id)
    await session.execute(update(Activity).where(*without_bike(user)).values(bike_id=bike.id))
    await session.commit()


async def add_part(session: AsyncSession, user: User, bike_id: uuid.UUID, new: NewPart) -> None:
    bike = await get_bike(session, user, bike_id)
    session.add(BikePart(**new.model_dump(), bike_id=bike.id))
    await session.commit()


async def get_part(session: AsyncSession, user: User, part_id: uuid.UUID) -> BikePart:
    query = select(BikePart).join(Bike, Bike.id == BikePart.bike_id)
    part = await session.scalar(query.where(Bike.user_id == user.id, BikePart.id == part_id))
    if part is None:
        raise BikeNotFound
    return part


async def change_part(session: AsyncSession, user: User, part_id: uuid.UUID, changes: PartChanges) -> None:
    part = await get_part(session, user, part_id)
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(part, name, value)
    await session.commit()


async def delete_part(session: AsyncSession, user: User, part_id: uuid.UUID) -> None:
    await session.delete(await get_part(session, user, part_id))
    await session.commit()
