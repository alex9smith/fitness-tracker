"""Every read and write of goals goes through here."""

from datetime import date, timedelta

from sqlalchemy import Date, cast, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.goals.models import Goal
from app.goals.schemas import Metric, Period, PeriodGoals, Progress
from app.rides.models import Ride
from app.users.models import User
from app.users.service import today

PAST_PERIODS: dict[Period, int] = {"week": 12, "month": 12, "year": 5}
ONE_DAY = timedelta(days=1)


def find_first_day(period: Period, day: date, week_start: int) -> date:
    if period == "week":
        return day - timedelta(days=(day.weekday() - week_start) % 7)
    return day.replace(day=1) if period == "month" else day.replace(month=1, day=1)


def find_last_day(period: Period, first_day: date) -> date:
    if period == "week":
        return first_day + timedelta(days=6)
    # Always lands in the next month or year, whatever its length.
    later = first_day + timedelta(days=31 if period == "month" else 366)
    return find_first_day(period, later, 0) - ONE_DAY


async def get_goals(session: AsyncSession, user: User) -> list[PeriodGoals]:
    now = today(user)
    periods: dict[Period, list[tuple[date, date]]] = {}
    for period, count in PAST_PERIODS.items():
        first_day = find_first_day(period, now, user.week_start)
        periods[period] = [(first_day, find_last_day(period, first_day))]
        for _ in range(count):
            last_day = first_day - ONE_DAY
            first_day = find_first_day(period, last_day, user.week_start)
            periods[period].append((first_day, last_day))

    oldest = min(dates[-1][0] for dates in periods.values())
    day = cast(Ride.local_start, Date)
    rows = await session.execute(
        select(day, func.count(), func.coalesce(func.sum(Ride.distance), 0))
        .where(Ride.user_id == user.id, Ride.local_start >= oldest)
        .group_by(day)
    )
    days = rows.all()
    goals = (await session.scalars(select(Goal).where(Goal.user_id == user.id).order_by(Goal.starts_on))).all()

    def find_target(period: Period, metric: Metric, last_day: date) -> float | None:
        targets = [
            goal.target
            for goal in goals
            if goal.period == period and goal.metric == metric and goal.starts_on <= last_day
        ]
        return targets[-1] if targets else None

    def find_progress(period: Period, first_day: date, last_day: date) -> Progress:
        inside = [(rides, distance) for day, rides, distance in days if first_day <= day <= last_day]
        return Progress(
            first_day=first_day,
            last_day=last_day,
            rides=sum(rides for rides, _ in inside),
            rides_target=find_target(period, "rides", last_day),
            distance=sum(distance for _, distance in inside),
            distance_target=find_target(period, "distance", last_day),
        )

    result = []
    for period, dates in periods.items():
        current, *past = [find_progress(period, *ends) for ends in dates]
        result.append(
            PeriodGoals(period=period, current=current, days_left=(current.last_day - now).days + 1, past=past)
        )
    return result


async def set_goal(session: AsyncSession, user: User, period: Period, metric: Metric, target: float | None) -> None:
    """Changes the goal for the current period and the ones after it."""
    first_day = find_first_day(period, today(user), user.week_start)
    await session.execute(
        delete(Goal).where(
            Goal.user_id == user.id, Goal.period == period, Goal.metric == metric, Goal.starts_on >= first_day
        )
    )
    # Two saves at once would both add a row, so the second replaces the first.
    await session.execute(
        insert(Goal)
        .values(user_id=user.id, period=period, metric=metric, starts_on=first_day, target=target)
        .on_conflict_do_update(index_elements=Goal.__table__.primary_key.columns, set_={"target": target})
    )
    await session.commit()
