import uuid

from fastapi import APIRouter, status

from app.db import SessionDep
from app.equipment import service
from app.equipment.schemas import AddActivities, EquipmentResponse, ItemChanges, NewItem, NewPart, PartChanges
from app.users.dependencies import UserDep

# Each change answers with all the equipment, because it can affect the rest.
router = APIRouter(prefix="/equipment", tags=["equipment"])


@router.get("")
async def get(session: SessionDep, user: UserDep) -> EquipmentResponse:
    return await service.get_equipment(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(new: NewItem, session: SessionDep, user: UserDep) -> EquipmentResponse:
    await service.add_item(session, user, new)
    return await service.get_equipment(session, user)


@router.patch("/{item_id}")
async def change(item_id: uuid.UUID, changes: ItemChanges, session: SessionDep, user: UserDep) -> EquipmentResponse:
    await service.change_item(session, user, item_id, changes)
    return await service.get_equipment(session, user)


@router.delete("/{item_id}")
async def delete(item_id: uuid.UUID, session: SessionDep, user: UserDep) -> EquipmentResponse:
    await service.delete_item(session, user, item_id)
    return await service.get_equipment(session, user)


@router.post("/{item_id}/activities")
async def add_activities(
    item_id: uuid.UUID, options: AddActivities, session: SessionDep, user: UserDep
) -> EquipmentResponse:
    """Gives it the activities that could have used it and have nothing else."""
    await service.add_activities(session, user, item_id, options.since)
    return await service.get_equipment(session, user)


@router.post("/{item_id}/parts", status_code=status.HTTP_201_CREATED)
async def add_part(item_id: uuid.UUID, new: NewPart, session: SessionDep, user: UserDep) -> EquipmentResponse:
    await service.add_part(session, user, item_id, new)
    return await service.get_equipment(session, user)


@router.patch("/parts/{part_id}")
async def change_part(
    part_id: uuid.UUID, changes: PartChanges, session: SessionDep, user: UserDep
) -> EquipmentResponse:
    await service.change_part(session, user, part_id, changes)
    return await service.get_equipment(session, user)


@router.delete("/parts/{part_id}")
async def delete_part(part_id: uuid.UUID, session: SessionDep, user: UserDep) -> EquipmentResponse:
    await service.delete_part(session, user, part_id)
    return await service.get_equipment(session, user)
