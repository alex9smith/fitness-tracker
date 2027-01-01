from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.db import SessionDep
from app.export import service
from app.users.dependencies import UserDep
from app.users.service import today

router = APIRouter(prefix="/export", tags=["export"])

CHUNK = 1024 * 1024


@router.get("")
async def export(session: SessionDep, user: UserDep) -> StreamingResponse:
    """All of the user's data, in a ZIP file."""
    name = f"cycling-{today(user)}.zip"
    file = await service.make_export(session, user)
    return StreamingResponse(
        iter(lambda: file.read(CHUNK), b""),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
        background=BackgroundTask(file.close),
    )
