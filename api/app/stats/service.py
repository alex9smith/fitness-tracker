"""Totals, records and streaks, worked out from the rides each time."""

from datetime import date, timedelta

from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.goals.service import find_first_day, get_day_totals, get_goal_streaks
from app.rides.models import Ride
from app.stats.schemas import Record, Stats, Streak, Totals, YearTotals
from app.users.models import User
from app.users.service import today

# Otherwise a sprint to the shops would be the fastest ride.
SPEED_RECORD_DISTANCE = 10_000
RECORDS = {
    "distance": [],
    "moving_time": [],
    "ascent": [Ride.ascent > 0],
    # Indoor bikes each have their own idea of speed.
    "average_speed": [Ride.indoor.is_(False), Ride.distance >= SPEED_RECORD_DISTANCE],
    "max_speed": [Ride.indoor.is_(False)],
}


async def get_stats(session: AsyncSession, user: User) -> Stats:
    years = await get_years(session, user)
    totals = Totals(
        rides=sum(year.rides for year in years),
        distance=sum(year.distance for year in years),
        moving_time=sum(year.moving_time for year in years),
        ascent=sum(year.ascent for year in years),
    )
    return Stats(
        totals=totals,
        years=years,
        records=await get_records(session, user),
        weeks=await get_week_streak(session, user),
        goals=await get_goal_streaks(session, user),
    )


async def get_years(session: AsyncSession, user: User) -> list[YearTotals]:
    year, month = extract("year", Ride.local_start), extract("month", Ride.local_start)
    rows = await session.execute(
        select(
            year,
            month,
            func.count(),
            func.coalesce(func.sum(Ride.distance), 0),
            func.sum(Ride.moving_time),
            func.coalesce(func.sum(Ride.ascent), 0),
        )
        .where(Ride.user_id == user.id)
        .group_by(year, month)
        .order_by(year.desc())
    )
    years: dict[int, YearTotals] = {}
    for year_number, month_number, rides, distance, moving_time, ascent in rows:
        empty = YearTotals(year=year_number, rides=0, distance=0, moving_time=0, ascent=0, months=[0] * 12)
        totals = years.setdefault(int(year_number), empty)
        totals.rides += rides
        totals.distance += distance
        totals.moving_time += moving_time
        totals.ascent += ascent
        totals.months[int(month_number) - 1] = distance
    return list(years.values())


async def get_records(session: AsyncSession, user: User) -> list[Record]:
    records = []
    for kind, conditions in RECORDS.items():
        column = getattr(Ride, kind)
        # The first ride to get there keeps the record.
        query = (
            select(column, Ride.id, Ride.name, Ride.local_start)
            .where(Ride.user_id == user.id, column.is_not(None), *conditions)
            .order_by(column.desc(), Ride.local_start)
            .limit(1)
        )
        for value, ride_id, name, local_start in await session.execute(query):
            records.append(Record(kind=kind, value=value, ride_id=ride_id, name=name, local_start=local_start))
    return records


async def get_week_streak(session: AsyncSession, user: User) -> Streak:
    week = timedelta(days=7)
    this_week = find_first_day("week", today(user), user.week_start)
    days = [day for day, _, _ in await get_day_totals(session, user)]
    # Leaves out rides with a date in the future.
    weeks = {start for day in days if (start := find_first_day("week", day, user.week_start)) <= this_week}

    def count_back(start: date) -> int:
        count = 0
        while start - count * week in weeks:
            count += 1
        return count

    # There is still time to ride this week, so not having done it yet doesn't end the streak.
    current = count_back(this_week if this_week in weeks else this_week - week)
    # Only counts from the last week of each streak.
    return Streak(current=current, longest=max((count_back(w) for w in weeks if w + week not in weeks), default=0))
