import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.db import SessionDep
from app.imports import service as imports
from app.imports.file import find_kind
from app.imports.parsed import MAX_FILE_SIZE, ImportFailed
from app.rides import service
from app.rides.schemas import (
    ManualRideChanges,
    MonthTotal,
    NewRide,
    RideChanges,
    RideDetails,
    RidePage,
    RidePath,
    RideRecording,
)
from app.users.dependencies import UserDep

router = APIRouter(prefix="/rides", tags=["rides"])


@router.get("")
async def list_rides(
    session: SessionDep, user: UserDep, indoor: bool | None = None, before: uuid.UUID | None = None
) -> RidePage:
    return await service.list_rides(session, user, indoor, before)


@router.get("/months")
async def get_months(session: SessionDep, user: UserDep, indoor: bool | None = None) -> list[MonthTotal]:
    return await service.get_month_totals(session, user, indoor)


@router.get("/paths")
async def get_paths(session: SessionDep, user: UserDep) -> list[RidePath]:
    """Where every ride went, for the heatmap."""
    return await service.get_paths(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(new: NewRide, session: SessionDep, user: UserDep) -> RideDetails:
    """Adds a ride by hand."""
    try:
        return RideDetails.model_validate(await service.add_manual_ride(session, user, new))
    except service.RideOverlaps as error:
        message = f"You already have a ride at that time: {error.ride.name}"
        raise HTTPException(status.HTTP_409_CONFLICT, message) from error


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload(file: UploadFile, session: SessionDep, user: UserDep) -> RideDetails:
    """Takes a FIT, GPX or TCX file, or a ZIP with one in it."""
    try:
        return RideDetails.model_validate(await imports.upload(session, user, await file.read(MAX_FILE_SIZE + 1)))
    except ImportFailed as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error


@router.get("/{ride_id}")
async def get(ride_id: uuid.UUID, session: SessionDep, user: UserDep) -> RideDetails:
    return RideDetails.model_validate(await service.get_ride(session, user, ride_id))


@router.patch("/{ride_id}")
async def change(
    ride_id: uuid.UUID, body: Annotated[dict[str, Any], Body()], session: SessionDep, user: UserDep
) -> RideDetails:
    """A ride added by hand can be changed completely. Others can only change their name, notes and indoor."""
    ride = await service.get_ride(session, user, ride_id)
    schema = ManualRideChanges if ride.source == "manual" else RideChanges
    try:
        changes = schema.model_validate(body)
    except ValidationError as error:
        raise RequestValidationError(error.errors(include_context=False)) from error
    return RideDetails.model_validate(await service.change_ride(session, user, ride, changes))


@router.delete("/{ride_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(ride_id: uuid.UUID, session: SessionDep, user: UserDep) -> None:
    await service.delete_ride(session, user, ride_id)


@router.get("/{ride_id}/recording")
async def get_recording(ride_id: uuid.UUID, session: SessionDep, user: UserDep) -> RideRecording:
    """What was recorded during the ride, for the map and charts."""
    return await service.get_recording(session, user, ride_id)


@router.get("/{ride_id}/file")
async def get_file(ride_id: uuid.UUID, session: SessionDep, user: UserDep) -> Response:
    """The original file."""
    content = await service.get_file(session, user, ride_id)
    headers = {"Content-Disposition": f'attachment; filename="{ride_id}.{find_kind(content)}"'}
    return Response(content, media_type="application/octet-stream", headers=headers)
