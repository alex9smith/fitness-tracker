"""Totals, records and streaks, worked out from the activities each time."""

from datetime import date, timedelta

from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity
from app.goals.service import find_first_day, get_day_totals, get_goal_streaks
from app.sports import SPORTS
from app.stats.schemas import Record, Stats, Streak, Totals, YearTotals
from app.users.models import User
from app.users.service import today


async def get_stats(session: AsyncSession, user: User, sport: str) -> Stats:
    years = await get_years(session, user, sport)
    totals = Totals(
        activities=sum(year.activities for year in years),
        distance=sum(year.distance for year in years),
        moving_time=sum(year.moving_time for year in years),
        ascent=sum(year.ascent for year in years),
    )
    return Stats(
        speed_record_distance=SPORTS[sport].speed_record_distance,
        totals=totals,
        years=years,
        records=await get_records(session, user, sport),
        weeks=await get_week_streak(session, user, sport),
        goals=await get_goal_streaks(session, user, sport),
    )


async def get_years(session: AsyncSession, user: User, sport: str) -> list[YearTotals]:
    year, month = extract("year", Activity.local_start), extract("month", Activity.local_start)
    rows = await session.execute(
        select(
            year,
            month,
            func.count(),
            func.coalesce(func.sum(Activity.distance), 0),
            func.sum(Activity.moving_time),
            func.coalesce(func.sum(Activity.ascent), 0),
        )
        .where(Activity.user_id == user.id, Activity.sport == sport)
        .group_by(year, month)
    )
    years: dict[int, YearTotals] = {}

    def find_year(number: int) -> YearTotals:
        empty = YearTotals(year=number, activities=0, distance=0, moving_time=0, ascent=0, months=[0] * 12)
        return years.setdefault(number, empty)

    for year_number, month_number, activities, distance, moving_time, ascent in rows:
        totals = find_year(int(year_number))
        totals.activities += activities
        totals.distance += distance
        totals.moving_time += moving_time
        totals.ascent += ascent
        totals.months[int(month_number) - 1] = distance
    if years:
        # So that a new year shows from its first day, before there is anything in it.
        find_year(today(user).year)
    return sorted(years.values(), key=lambda totals: totals.year, reverse=True)


async def get_records(session: AsyncSession, user: User, sport: str) -> list[Record]:
    # Indoor bikes and treadmills each have their own idea of speed.
    outdoor = Activity.indoor.is_(False)
    kinds = {
        "distance": [],
        "moving_time": [],
        "ascent": [Activity.ascent > 0],
        "average_speed": [outdoor, Activity.distance >= SPORTS[sport].speed_record_distance],
        "max_speed": [outdoor],
    }
    records = []
    for kind, conditions in kinds.items():
        column = getattr(Activity, kind)
        # The first activity to get there keeps the record.
        query = (
            select(column, Activity.id, Activity.name, Activity.local_start)
            .where(Activity.user_id == user.id, Activity.sport == sport, column.is_not(None), *conditions)
            .order_by(column.desc(), Activity.local_start)
            .limit(1)
        )
        for value, activity_id, name, local_start in await session.execute(query):
            records.append(Record(kind=kind, value=value, activity_id=activity_id, name=name, local_start=local_start))
    return records


async def get_week_streak(session: AsyncSession, user: User, sport: str) -> Streak:
    week = timedelta(days=7)
    this_week = find_first_day("week", today(user), user.week_start)
    days = [day for day, _, _ in await get_day_totals(session, user, sport)]
    # Leaves out activities with a date in the future.
    weeks = {start for day in days if (start := find_first_day("week", day, user.week_start)) <= this_week}

    def count_back(start: date) -> int:
        count = 0
        while start - count * week in weeks:
            count += 1
        return count

    # There is still time this week, so not having done it yet doesn't end the streak.
    current = count_back(this_week if this_week in weeks else this_week - week)
    # Only counts from the last week of each streak.
    return Streak(current=current, longest=max((count_back(w) for w in weeks if w + week not in weeks), default=0))
