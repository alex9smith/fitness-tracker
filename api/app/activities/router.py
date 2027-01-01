import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Body, Form, HTTPException, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.activities import service
from app.activities.schemas import (
    ActivityChanges,
    ActivityDetails,
    ActivityPage,
    ActivityPath,
    ActivityRecording,
    ManualActivityChanges,
    MonthTotal,
    NewActivity,
)
from app.db import SessionDep
from app.imports import service as imports
from app.imports.file import find_kind
from app.imports.parsed import MAX_FILE_SIZE, ImportFailed
from app.sports import SportName
from app.users.dependencies import UserDep

router = APIRouter(prefix="/activities", tags=["activities"])


@router.get("")
async def list_activities(
    session: SessionDep,
    user: UserDep,
    sport: SportName | None = None,
    indoor: bool | None = None,
    before: uuid.UUID | None = None,
) -> ActivityPage:
    return await service.list_activities(session, user, sport, indoor, before)


@router.get("/sports")
async def get_sports(session: SessionDep, user: UserDep) -> list[SportName]:
    """The sports that the user has done, starting with the latest."""
    return await service.get_sports(session, user)


@router.get("/months")
async def get_months(
    session: SessionDep, user: UserDep, sport: SportName | None = None, indoor: bool | None = None
) -> list[MonthTotal]:
    return await service.get_month_totals(session, user, sport, indoor)


@router.get("/paths")
async def get_paths(session: SessionDep, user: UserDep) -> list[ActivityPath]:
    """Where every activity went, for the heatmap."""
    return await service.get_paths(session, user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(new: NewActivity, session: SessionDep, user: UserDep) -> ActivityDetails:
    """Adds an activity by hand."""
    try:
        return ActivityDetails.model_validate(await service.add_manual_activity(session, user, new))
    except service.ActivityOverlaps as error:
        message = f"You already have an activity at that time: {error.activity.name}"
        raise HTTPException(status.HTTP_409_CONFLICT, message) from error


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile, session: SessionDep, user: UserDep, sport: Annotated[SportName, Form()] = "cycling"
) -> ActivityDetails:
    """Takes a FIT, GPX or TCX file, or a ZIP with one in it. The sport is for files that don't say."""
    try:
        return ActivityDetails.model_validate(
            await imports.upload(session, user, await file.read(MAX_FILE_SIZE + 1), sport)
        )
    except ImportFailed as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error


@router.get("/{activity_id}")
async def get(activity_id: uuid.UUID, session: SessionDep, user: UserDep) -> ActivityDetails:
    return ActivityDetails.model_validate(await service.get_activity(session, user, activity_id))


@router.patch("/{activity_id}")
async def change(
    activity_id: uuid.UUID, body: Annotated[dict[str, Any], Body()], session: SessionDep, user: UserDep
) -> ActivityDetails:
    """An activity added by hand can be changed completely. Others only have some fields that can change."""
    activity = await service.get_activity(session, user, activity_id)
    schema = ManualActivityChanges if activity.source == "manual" else ActivityChanges
    try:
        changes = schema.model_validate(body)
    except ValidationError as error:
        raise RequestValidationError(error.errors(include_context=False)) from error
    return ActivityDetails.model_validate(await service.change_activity(session, user, activity, changes))


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(activity_id: uuid.UUID, session: SessionDep, user: UserDep) -> None:
    await service.delete_activity(session, user, activity_id)


@router.get("/{activity_id}/recording")
async def get_recording(activity_id: uuid.UUID, session: SessionDep, user: UserDep) -> ActivityRecording:
    """What was recorded during the activity, for the map and charts."""
    return await service.get_recording(session, user, activity_id)


@router.get("/{activity_id}/file")
async def get_file(activity_id: uuid.UUID, session: SessionDep, user: UserDep) -> Response:
    """The original file."""
    content = await service.get_file(session, user, activity_id)
    headers = {"Content-Disposition": f'attachment; filename="{activity_id}.{find_kind(content)}"'}
    return Response(content, media_type="application/octet-stream", headers=headers)
