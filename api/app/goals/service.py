"""Every read and write of goals goes through here."""

from collections import defaultdict
from datetime import date, timedelta
from itertools import groupby, takewhile

from sqlalchemy import Date, Row, cast, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity
from app.activities.service import get_sports
from app.goals.models import Goal
from app.goals.schemas import GoalStreak, Metric, Period, PeriodGoals, Progress, SportGoals
from app.sports import SPORTS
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


async def get_day_totals(session: AsyncSession, user: User, sport: str, since: date | None = None) -> list[Row]:
    """The number of activities and the distance, for each day that has any."""
    day = cast(Activity.local_start, Date)
    query = select(day, func.count(), func.coalesce(func.sum(Activity.distance), 0)).where(
        Activity.user_id == user.id, Activity.sport == sport
    )
    if since:
        query = query.where(Activity.local_start >= since)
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


async def get_goal_streaks(session: AsyncSession, user: User, sport: str) -> list[GoalStreak]:
    """For each goal that the user has now."""
    goals = [goal for goal in await get_all_goals(session, user) if goal.sport == sport]
    if not goals:
        return []
    # A year before is enough for the start of any period that the first goal began in.
    days = await get_day_totals(session, user, sport, goals[0].starts_on - timedelta(days=366))
    return [
        streak
        for period in PAST_PERIODS
        for metric in ("activities", "distance")
        if (streak := find_streak(goals, days, period, metric, user))
    ]


def find_streak(goals: list[Goal], days: list[Row], period: Period, metric: Metric, user: User) -> GoalStreak | None:
    first_day = find_first_day(period, today(user), user.week_start)
    last_day = find_last_day(period, first_day)
    if find_target(goals, period, metric, last_day) is None:
        return None

    done: dict[date, float] = defaultdict(float)
    for day, activities, distance in days:
        done[find_first_day(period, day, user.week_start)] += activities if metric == "activities" else distance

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


async def get_goals(session: AsyncSession, user: User) -> list[SportGoals]:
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
    all_goals = await get_all_goals(session, user)
    done = await get_sports(session, user)
    result = []
    for sport in SPORTS:
        goals = [goal for goal in all_goals if goal.sport == sport]
        days = await get_day_totals(session, user, sport, oldest)
        progress = [find_progress(goals, days, period, dates, now) for period, dates in periods.items()]
        has_goal = any(item.current.activities_target or item.current.distance_target for item in progress)
        result.append(SportGoals(sport=sport, is_used=sport in done or has_goal, periods=progress))
    return result


def find_progress(
    goals: list[Goal], days: list[Row], period: Period, dates: list[tuple[date, date]], now: date
) -> PeriodGoals:
    def in_period(first_day: date, last_day: date) -> Progress:
        inside = [(activities, distance) for day, activities, distance in days if first_day <= day <= last_day]
        return Progress(
            first_day=first_day,
            last_day=last_day,
            activities=sum(activities for activities, _ in inside),
            activities_target=find_target(goals, period, "activities", last_day),
            distance=sum(distance for _, distance in inside),
            distance_target=find_target(goals, period, "distance", last_day),
        )

    current, *past = [in_period(*ends) for ends in dates]
    return PeriodGoals(period=period, current=current, days_left=(current.last_day - now).days + 1, past=past)


async def set_goal(
    session: AsyncSession, user: User, sport: str, period: Period, metric: Metric, target: float | None
) -> None:
    """Changes the goal for the current period and the ones after it."""
    first_day = find_first_day(period, today(user), user.week_start)
    key = {"user_id": user.id, "sport": sport, "period": period, "metric": metric}
    await session.execute(delete(Goal).filter_by(**key).where(Goal.starts_on >= first_day))
    # Two saves at once would both add a row, so the second replaces the first.
    await session.execute(
        insert(Goal)
        .values(**key, starts_on=first_day, target=target)
        .on_conflict_do_update(index_elements=Goal.__table__.primary_key.columns, set_={"target": target})
    )
    await session.commit()
