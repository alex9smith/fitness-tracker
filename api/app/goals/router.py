from fastapi import APIRouter

from app.db import SessionDep
from app.goals import service
from app.goals.schemas import GoalChange, Metric, Period, PeriodGoals
from app.users.dependencies import UserDep

router = APIRouter(prefix="/goals", tags=["goals"])


@router.get("")
async def get(session: SessionDep, user: UserDep) -> list[PeriodGoals]:
    """Progress in the current week, month and year, and in past ones."""
    return await service.get_goals(session, user)


@router.put("/{period}/{metric}")
async def set_goal(
    period: Period, metric: Metric, change: GoalChange, session: SessionDep, user: UserDep
) -> list[PeriodGoals]:
    await service.set_goal(session, user, period, metric, change.target)
    return await service.get_goals(session, user)
