"""Every read and write of goals goes through here."""

from collections import defaultdict
from datetime import date, timedelta
from itertools import groupby, takewhile

from sqlalchemy import Date, Row, cast, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.goals.models import Goal
from app.goals.schemas import GoalStreak, Metric, Period, PeriodGoals, Progress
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


async def get_day_totals(session: AsyncSession, user: User, since: date | None = None) -> list[Row]:
    """The number of rides and the distance, for each day that has any."""
    day = cast(Ride.local_start, Date)
    query = select(day, func.count(), func.coalesce(func.sum(Ride.distance), 0)).where(Ride.user_id == user.id)
    if since:
        query = query.where(Ride.local_start >= since)
    return (await session.execute(query.group_by(day))).all()


async def get_all_goals(session: AsyncSession, user: User) -> list[Goal]:
    return (await session.scalars(select(Goal).where(Goal.user_id == user.id).order_by(Goal.starts_on))).all()


def find_target(goals: list[Goal], period: Period, metric: Metric, last_day: date) -> float | None:
    """The goal for the period that ends on this day."""
    targets = [
        goal.target for goal in goals if (goal.period, goal.metric) == (period, metric) and goal.starts_on <= last_day
    ]
    return targets[-1] if targets else None


def is_met(value: float, target: float) -> bool:
    """Distances within a metre of the goal meet it, because miles don't convert exactly. The frontend does the same."""
    return value >= target - (1 if target > 1000 else 0)


async def get_goal_streaks(session: AsyncSession, user: User) -> list[GoalStreak]:
    """For each goal that the user has now."""
    goals = await get_all_goals(session, user)
    if not goals:
        return []
    # A year before is enough for the start of any period that the first goal began in.
    days = await get_day_totals(session, user, goals[0].starts_on - timedelta(days=366))
    return [
        streak
        for period in PAST_PERIODS
        for metric in ("rides", "distance")
        if (streak := find_streak(goals, days, period, metric, user))
    ]


def find_streak(goals: list[Goal], days: list[Row], period: Period, metric: Metric, user: User) -> GoalStreak | None:
    first_day = find_first_day(period, today(user), user.week_start)
    last_day = find_last_day(period, first_day)
    if find_target(goals, period, metric, last_day) is None:
        return None

    done: dict[date, float] = defaultdict(float)
    for day, rides, distance in days:
        done[find_first_day(period, day, user.week_start)] += rides if metric == "rides" else distance

    # Newest first. A period without a goal ends a streak too.
    began = min(goal.starts_on for goal in goals if (goal.period, goal.metric) == (period, metric))
    met = []
    while last_day >= began:
        target = find_target(goals, period, metric, last_day)
        met.append(target is not None and is_met(done[first_day], target))
        last_day = first_day - ONE_DAY
        first_day = find_first_day(period, last_day, user.week_start)

    runs = [len(list(run)) for was_met, run in groupby(met) if was_met]
    # There is still time to meet the current one.
    current = len(list(takewhile(bool, met if met[0] else met[1:])))
    return GoalStreak(period=period, metric=metric, current=current, longest=max(runs, default=0))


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
    days = await get_day_totals(session, user, oldest)
    goals = await get_all_goals(session, user)

    def find_progress(period: Period, first_day: date, last_day: date) -> Progress:
        inside = [(rides, distance) for day, rides, distance in days if first_day <= day <= last_day]
        return Progress(
            first_day=first_day,
            last_day=last_day,
            rides=sum(rides for rides, _ in inside),
            rides_target=find_target(goals, period, "rides", last_day),
            distance=sum(distance for _, distance in inside),
            distance_target=find_target(goals, period, "distance", last_day),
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
