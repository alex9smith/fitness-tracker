from fastapi import APIRouter

from app.db import SessionDep
from app.sports import SportName
from app.stats import service
from app.stats.schemas import Stats
from app.users.dependencies import UserDep

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
async def get(sport: SportName, session: SessionDep, user: UserDep) -> Stats:
    return await service.get_stats(session, user, sport)
