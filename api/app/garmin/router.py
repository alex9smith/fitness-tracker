from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.db import SessionDep
from app.garmin import service
from app.garmin.client import GarminError
from app.garmin.schemas import GarminStatus, NewConnection
from app.garmin.sync import Synchroniser
from app.users.dependencies import UserDep

router = APIRouter(prefix="/garmin", tags=["garmin"])


def get_synchroniser(request: Request) -> Synchroniser:
    return request.app.state.garmin


SyncDep = Annotated[Synchroniser, Depends(get_synchroniser)]


@router.get("")
async def get(session: SessionDep, sync: SyncDep, user: UserDep) -> GarminStatus:
    return await service.get_status(session, sync, user)


@router.put("")
async def connect(new: NewConnection, session: SessionDep, sync: SyncDep, user: UserDep) -> GarminStatus:
    """Saves a key for Garmin's Personal API, and starts getting activities."""
    try:
        await service.connect(session, sync, user, new)
    except GarminError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return await service.get_status(session, sync, user)


@router.delete("")
async def disconnect(session: SessionDep, sync: SyncDep, user: UserDep) -> GarminStatus:
    await service.disconnect(session, sync, user)
    return await service.get_status(session, sync, user)


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
async def sync_now(session: SessionDep, sync: SyncDep, user: UserDep) -> GarminStatus:
    """Starts looking for new activities. Ask for the status to find out when it has finished."""
    try:
        await service.sync_now(session, sync, user)
    except service.CantSync as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    return await service.get_status(session, sync, user)
