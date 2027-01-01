import uuid

from fastapi import APIRouter, status

from app.bikes import service
from app.bikes.schemas import BikeChanges, Bikes, NewBike, NewPart, PartChanges
from app.db import SessionDep
from app.users.dependencies import UserDep

# Each change answers with every bike, because it can affect the others.
router = APIRouter(prefix="/bikes", tags=["bikes"])


@router.get("")
async def get(session: SessionDep, user: UserDep) -> Bikes:
    return await service.get_bikes(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(new: NewBike, session: SessionDep, user: UserDep) -> Bikes:
    await service.add_bike(session, user, new)
    return await service.get_bikes(session, user)


@router.patch("/{bike_id}")
async def change(bike_id: uuid.UUID, changes: BikeChanges, session: SessionDep, user: UserDep) -> Bikes:
    await service.change_bike(session, user, bike_id, changes)
    return await service.get_bikes(session, user)


@router.delete("/{bike_id}")
async def delete(bike_id: uuid.UUID, session: SessionDep, user: UserDep) -> Bikes:
    await service.delete_bike(session, user, bike_id)
    return await service.get_bikes(session, user)


@router.post("/{bike_id}/rides")
async def add_rides(bike_id: uuid.UUID, session: SessionDep, user: UserDep) -> Bikes:
    """Gives the bike every outdoor ride that has none."""
    await service.add_rides(session, user, bike_id)
    return await service.get_bikes(session, user)


@router.post("/{bike_id}/parts", status_code=status.HTTP_201_CREATED)
async def add_part(bike_id: uuid.UUID, new: NewPart, session: SessionDep, user: UserDep) -> Bikes:
    await service.add_part(session, user, bike_id, new)
    return await service.get_bikes(session, user)


@router.patch("/parts/{part_id}")
async def change_part(part_id: uuid.UUID, changes: PartChanges, session: SessionDep, user: UserDep) -> Bikes:
    await service.change_part(session, user, part_id, changes)
    return await service.get_bikes(session, user)


@router.delete("/parts/{part_id}")
async def delete_part(part_id: uuid.UUID, session: SessionDep, user: UserDep) -> Bikes:
    await service.delete_part(session, user, part_id)
    return await service.get_bikes(session, user)
