from datetime import date, timedelta

import pytest
from sqlalchemy import update

from app.goals import service as goals
from app.goals.models import Goal
from app.stats import service as stats
from tests.test_activities import add

URL = "/api/v1/stats"
# A Wednesday.
TODAY = date(2026, 6, 10)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    for module in (goals, stats):
        monkeypatch.setattr(module, "today", lambda _: TODAY)


async def activity(client, days_ago, **values):
    return await add(client, local_start=f"{TODAY - timedelta(days=days_ago)}T10:00:00", **values)


async def get(client, sport="cycling"):
    response = await client.get(URL, params={"sport": sport})
    assert response.status_code == 200
    return response.json()


async def test_no_activities(client):
    nothing = {"activities": 0, "distance": 0, "moving_time": 0, "ascent": 0}
    weeks = {"current": 0, "longest": 0}
    result = await get(client)
    assert result.pop("speed_record_distance") == 10000
    assert result == {"totals": nothing, "years": [], "records": [], "weeks": weeks, "goals": []}


async def test_years(client):
    await add(client, local_start="2025-12-31T23:30:00", distance=1000, ascent=10)
    await add(client, local_start="2026-01-01T00:30:00", distance=None)
    await add(client, local_start="2026-01-02T10:00:00", distance=3000)
    result = await get(client)
    assert [(year["year"], year["activities"], year["distance"]) for year in result["years"]] == [
        (2026, 2, 3000),
        (2025, 1, 1000),
    ]
    assert result["years"][0]["months"] == [3000] + [0] * 11
    assert result["years"][1]["months"] == [0] * 11 + [1000]
    assert result["totals"] == {"activities": 3, "distance": 4000, "moving_time": 10800, "ascent": 10}


async def test_this_year_is_always_there(client):
    await add(client, local_start="2024-05-05T10:00:00", distance=1000)
    result = await get(client)
    assert [(year["year"], year["activities"]) for year in result["years"]] == [(2026, 0), (2024, 1)]
    assert result["years"][0]["months"] == [0] * 12
    assert result["totals"]["activities"] == 1


async def test_records(client):
    short = await activity(client, 1, distance=5000, moving_time=300, ascent=0)
    first = await activity(client, 9, distance=20000, moving_time=3600)
    await activity(client, 2, distance=20000, moving_time=3600)
    indoor = await activity(client, 3, distance=19000, moving_time=3700, indoor=True)
    slow = await activity(client, 4, distance=15000, moving_time=3000, ascent=100)
    records = {record["kind"]: record for record in (await get(client))["records"]}
    assert {kind: record["activity_id"] for kind, record in records.items()} == {
        "distance": first["id"],
        "moving_time": indoor["id"],
        "ascent": slow["id"],
        "average_speed": first["id"],
    }
    assert short["id"] not in [record["activity_id"] for record in records.values()]


@pytest.mark.parametrize(
    ("days_ago", "expected"),
    [
        ([0], (1, 1)),
        # Nothing yet this week, which started 2 days ago.
        ([3, 10], (2, 2)),
        ([10], (0, 1)),
        ([0, 3, 30, 37, 44], (2, 3)),
        # A date in the future.
        ([-7, 0], (1, 1)),
    ],
)
async def test_weeks_in_a_row(client, days_ago, expected):
    for days in days_ago:
        await activity(client, days)
    weeks = (await get(client))["weeks"]
    assert (weeks["current"], weeks["longest"]) == expected


async def set_goal(client, sessions, metric, target, starts_on):
    await client.put(f"/api/v1/goals/cycling/week/{metric}", json={"target": target})
    async with sessions() as session:
        now = goals.find_first_day("week", TODAY, 0)
        await session.execute(
            update(Goal).where(Goal.metric == metric, Goal.starts_on == now).values(starts_on=starts_on)
        )
        await session.commit()


async def test_goal_streaks(client, sessions):
    await set_goal(client, sessions, "activities", 1, date(2026, 5, 4))
    await set_goal(client, sessions, "distance", 10000, date(2026, 6, 1))
    # Each week from 4 May, except for the one of 18 May. The first is from before there was a goal.
    for days in (44, 37, 30, 16, 9, 3):
        await activity(client, days, distance=9999.5)
    assert (await get(client))["goals"] == [
        {"period": "week", "metric": "activities", "current": 2, "longest": 2},
        {"period": "week", "metric": "distance", "current": 1, "longest": 1},
    ]
    await activity(client, 0)
    assert [goal["current"] for goal in (await get(client))["goals"]] == [3, 2]


async def test_removed_goals_have_no_streak(client, sessions):
    await set_goal(client, sessions, "activities", 1, date(2026, 5, 4))
    await client.put("/api/v1/goals/cycling/week/activities", json={"target": None})
    assert (await get(client))["goals"] == []


async def test_sports_are_separate(client):
    await activity(client, 0, distance=30000)
    run = await activity(client, 1, sport="running", distance=5000)
    await client.put("/api/v1/goals/running/week/distance", json={"target": 4000})
    result = await get(client, "running")
    assert (result["totals"]["activities"], result["totals"]["distance"]) == (1, 5000)
    assert {record["activity_id"] for record in result["records"]} == {run["id"]}
    assert "average_speed" in [record["kind"] for record in result["records"]]
    assert len(result["goals"]) == 1
    assert (await get(client))["goals"] == []


async def test_only_your_own(client, make_client):
    await activity(client, 1)
    assert (await get(make_client(dev_user_email="other@example.com")))["totals"]["activities"] == 0
