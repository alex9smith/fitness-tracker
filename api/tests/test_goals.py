import asyncio
from datetime import UTC, date, datetime

import pytest

from app.goals.service import find_first_day, find_last_day
from app.users import service as users
from tests.test_activities import add

URL = "/api/v1/goals"


@pytest.fixture
def set_now(monkeypatch):
    def set_now(*values):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(*values, tzinfo=UTC).astimezone(tz)

        monkeypatch.setattr(users, "datetime", Clock)

    # A Wednesday.
    set_now(2026, 6, 10, 12)
    return set_now


async def get(client, period, sport="cycling"):
    goals = next(goals for goals in (await client.get(URL)).json() if goals["sport"] == sport)
    return next(progress for progress in goals["periods"] if progress["period"] == period)


async def set_goal(client, period, metric, target, sport="cycling"):
    response = await client.put(f"{URL}/{sport}/{period}/{metric}", json={"target": target})
    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    ("period", "day", "week_start", "first", "last"),
    [
        ("week", date(2026, 6, 10), 0, date(2026, 6, 8), date(2026, 6, 14)),
        ("week", date(2026, 6, 8), 0, date(2026, 6, 8), date(2026, 6, 14)),
        ("week", date(2026, 6, 10), 6, date(2026, 6, 7), date(2026, 6, 13)),
        ("week", date(2027, 1, 1), 0, date(2026, 12, 28), date(2027, 1, 3)),
        ("month", date(2028, 2, 29), 0, date(2028, 2, 1), date(2028, 2, 29)),
        ("month", date(2026, 1, 31), 0, date(2026, 1, 1), date(2026, 1, 31)),
        ("month", date(2026, 12, 31), 0, date(2026, 12, 1), date(2026, 12, 31)),
        ("year", date(2028, 12, 31), 0, date(2028, 1, 1), date(2028, 12, 31)),
        ("year", date(2027, 1, 1), 0, date(2027, 1, 1), date(2027, 12, 31)),
    ],
)
def test_ends_of_periods(period, day, week_start, first, last):
    assert find_first_day(period, day, week_start) == first
    assert find_last_day(period, first) == last


async def test_progress(client, set_now):
    await set_goal(client, "week", "activities", 3)
    await set_goal(client, "week", "distance", 50000)
    await add(client, local_start="2026-06-07T23:59:59", distance=7000)
    await add(client, local_start="2026-06-08T00:00:00", distance=10000)
    await add(client, local_start="2026-06-10T09:00:00", distance=None, indoor=True)
    await add(client, local_start="2026-01-01T09:00:00", distance=1000)

    week = await get(client, "week")
    assert week["current"] == {
        "first_day": "2026-06-08",
        "last_day": "2026-06-14",
        "activities": 2,
        "activities_target": 3,
        "distance": 10000,
        "distance_target": 50000,
    }
    assert week["days_left"] == 5
    assert len(week["past"]) == 12
    last_week = week["past"][0]
    # There was no goal last week.
    assert (last_week["activities"], last_week["distance"], last_week["activities_target"]) == (1, 7000, None)

    month, year = await get(client, "month"), await get(client, "year")
    assert (month["current"]["activities"], month["current"]["distance"], month["days_left"]) == (3, 17000, 21)
    assert (year["current"]["activities"], year["current"]["distance"]) == (4, 18000)
    assert month["current"]["activities_target"] is None


async def test_changing_a_goal_keeps_past_ones(client, set_now):
    await set_goal(client, "month", "activities", 8)
    set_now(2026, 7, 20, 12)
    await set_goal(client, "month", "activities", 10)
    await set_goal(client, "month", "activities", 12)
    set_now(2026, 9, 1, 12)
    await set_goal(client, "month", "activities", None)
    month = await get(client, "month")
    targets = [progress["activities_target"] for progress in [month["current"], *month["past"]]]
    assert targets[:6] == [None, 12, 12, 8, None, None]


async def test_periods_change_at_midnight_for_the_user(client, set_now):
    set_now(2026, 6, 30, 23, 30)
    assert (await get(client, "month"))["current"]["first_day"] == "2026-06-01"
    # Already 1 July there, because of summer time.
    await client.patch("/api/v1/me", json={"timezone": "Europe/London"})
    assert (await get(client, "month"))["current"]["first_day"] == "2026-07-01"


async def test_a_new_week_start_keeps_the_goal(client, set_now):
    await set_goal(client, "week", "activities", 3)
    for day in range(7):
        await client.patch("/api/v1/me", json={"week_start": day})
        assert (await get(client, "week"))["current"]["activities_target"] == 3


async def test_goals_belong_to_one_user(client, make_client, set_now):
    await set_goal(client, "year", "distance", 1000)
    await add(client)
    other = await get(make_client(dev_user_email="other@example.com"), "year")
    assert (other["current"]["activities"], other["current"]["distance_target"]) == (0, None)


async def test_saving_twice_at_once(client):
    await client.get(URL)
    await asyncio.gather(*(set_goal(client, "week", "activities", target) for target in range(1, 6)))


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ("cycling/week/activities", 0),
        ("cycling/week/activities", -1),
        ("cycling/day/activities", 1),
        ("cycling/week/climbing", 1),
        ("chess/week/activities", 1),
    ],
)
async def test_bad_goal(client, path, target):
    assert (await client.put(f"{URL}/{path}", json={"target": target})).status_code == 422


async def test_each_sport_has_its_own(client, set_now):
    async def used():
        return [goals["sport"] for goals in (await client.get(URL)).json() if goals["is_used"]]

    assert await used() == []
    await set_goal(client, "week", "distance", 20000, sport="running")
    assert await used() == ["running"]
    await add(client, local_start="2026-06-09T09:00:00")
    await add(client, sport="running", local_start="2026-06-09T12:00:00", distance=5000)
    assert await used() == ["cycling", "running"]
    ride, run = await get(client, "week"), await get(client, "week", "running")
    assert (ride["current"]["distance"], ride["current"]["distance_target"]) == (20000, None)
    assert (run["current"]["distance"], run["current"]["distance_target"]) == (5000, 20000)
