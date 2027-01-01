"""Every read and write of equipment goes through here. Each function only touches the given user's equipment."""

import uuid
from datetime import date

from sqlalchemy import Date, cast, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity
from app.equipment.models import Equipment, EquipmentPart
from app.equipment.schemas import (
    EquipmentResponse,
    ItemChanges,
    ItemResponse,
    NewItem,
    NewPart,
    PartChanges,
    PartResponse,
)
from app.sports import EQUIPMENT_KINDS, SPORTS
from app.users.models import User

# Indoor rides are often on a bike that stays there, but a treadmill wears shoes out like a road does.
USED_INDOORS = {"shoes"}


class EquipmentNotFound(Exception):
    pass


async def get_equipment(session: AsyncSession, user: User) -> EquipmentResponse:
    rows = await session.execute(
        select(Equipment, func.count(Activity.id), func.coalesce(func.sum(Activity.distance), 0))
        .outerjoin(Activity, Activity.equipment_id == Equipment.id)
        .where(Equipment.user_id == user.id)
        .group_by(Equipment.id)
        .order_by(Equipment.is_retired, Equipment.created_at, Equipment.id)
    )
    items = {
        item.id: ItemResponse(
            id=item.id,
            kind=item.kind,
            name=item.name,
            is_default=item.is_default,
            is_retired=item.is_retired,
            distance_before=item.distance_before,
            distance=item.distance_before + distance,
            replace_after=item.replace_after,
            activities=activities,
            parts=[],
        )
        for item, activities, distance in rows
    }
    in_use = (Activity.equipment_id == Equipment.id) & (cast(Activity.local_start, Date) >= EquipmentPart.since)
    parts = await session.execute(
        select(EquipmentPart, func.coalesce(func.sum(Activity.distance), 0))
        .join(Equipment, Equipment.id == EquipmentPart.equipment_id)
        .outerjoin(Activity, in_use)
        .where(Equipment.user_id == user.id)
        .group_by(EquipmentPart.id)
        .order_by(EquipmentPart.created_at, EquipmentPart.id)
    )
    for part, distance in parts:
        response = PartResponse(id=part.id, name=part.name, since=part.since, every=part.every, distance=distance)
        items[part.equipment_id].parts.append(response)
    without = {
        kind: await session.scalar(select(func.count()).select_from(Activity).where(*without_any(user, kind)))
        for kind in EQUIPMENT_KINDS
    }
    return EquipmentResponse(equipment=list(items.values()), without=without)


def without_any(user: User, kind: str) -> list:
    conditions = [
        Activity.user_id == user.id,
        Activity.sport.in_([name for name, sport in SPORTS.items() if sport.equipment == kind]),
        Activity.equipment_id.is_(None),
    ]
    if kind not in USED_INDOORS:
        conditions.append(Activity.indoor.is_(False))
    return conditions


async def get_item(session: AsyncSession, user: User, item_id: uuid.UUID) -> Equipment:
    item = await session.scalar(select(Equipment).where(Equipment.user_id == user.id, Equipment.id == item_id))
    if item is None:
        raise EquipmentNotFound
    return item


async def find_default(session: AsyncSession, user: User, sport: str, indoor: bool) -> uuid.UUID | None:
    """What a new activity uses."""
    kind = SPORTS[sport].equipment
    if kind is None or (indoor and kind not in USED_INDOORS):
        return None
    return await session.scalar(find_defaults(user, kind))


def find_defaults(user: User, kind: str):
    return select(Equipment.id).where(Equipment.user_id == user.id, Equipment.kind == kind, Equipment.is_default)


async def add_item(session: AsyncSession, user: User, new: NewItem) -> None:
    """New activities use it if nothing else of its kind has that job."""
    # Two added at once would both get it.
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    is_default = await session.scalar(find_defaults(user, new.kind)) is None
    session.add(Equipment(**new.model_dump(), user_id=user.id, is_default=is_default))
    await session.commit()


async def change_item(session: AsyncSession, user: User, item_id: uuid.UUID, changes: ItemChanges) -> None:
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    item = await get_item(session, user, item_id)
    values = changes.model_dump(exclude_unset=True)
    if changes.is_retired:
        values["is_default"] = False
    elif changes.is_default:
        values["is_retired"] = False
        others = [Equipment.user_id == user.id, Equipment.kind == item.kind, Equipment.id != item.id]
        await session.execute(update(Equipment).where(*others).values(is_default=False))
    for name, value in values.items():
        setattr(item, name, value)
    await session.commit()


async def delete_item(session: AsyncSession, user: User, item_id: uuid.UUID) -> None:
    """Its activities stay, without any."""
    await session.delete(await get_item(session, user, item_id))
    await session.commit()


async def add_activities(session: AsyncSession, user: User, item_id: uuid.UUID, since: date | None) -> None:
    """Gives it every activity that could have used it and has nothing else, from that day on."""
    item = await get_item(session, user, item_id)
    conditions = without_any(user, item.kind)
    if since:
        conditions.append(cast(Activity.local_start, Date) >= since)
    await session.execute(update(Activity).where(*conditions).values(equipment_id=item.id))
    await session.commit()


async def add_part(session: AsyncSession, user: User, item_id: uuid.UUID, new: NewPart) -> None:
    item = await get_item(session, user, item_id)
    session.add(EquipmentPart(**new.model_dump(), equipment_id=item.id))
    await session.commit()


async def get_part(session: AsyncSession, user: User, part_id: uuid.UUID) -> EquipmentPart:
    query = select(EquipmentPart).join(Equipment, Equipment.id == EquipmentPart.equipment_id)
    part = await session.scalar(query.where(Equipment.user_id == user.id, EquipmentPart.id == part_id))
    if part is None:
        raise EquipmentNotFound
    return part


async def change_part(session: AsyncSession, user: User, part_id: uuid.UUID, changes: PartChanges) -> None:
    part = await get_part(session, user, part_id)
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(part, name, value)
    await session.commit()


async def delete_part(session: AsyncSession, user: User, part_id: uuid.UUID) -> None:
    await session.delete(await get_part(session, user, part_id))
    await session.commit()
