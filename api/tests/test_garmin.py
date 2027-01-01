import asyncio
import logging
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from sqlalchemy import select, text, update

from app.garmin import client as garmin_client
from app.garmin import sync as garmin_sync
from app.garmin.keys import KeyBox, KeyUnreadable
from app.garmin.models import GarminConnection
from tests.fit_files import RUNNING, make_fit
from tests.test_fit import zipped

URL = "/api/v1/garmin"
ACTIVITIES = "/api/v1/activities"
KEY = "a-secret-garmin-key"


class FakeGarmin:
    """Answers like Garmin, as far as its own client shows."""

    def __init__(self) -> None:
        self.activities: list[dict] = []
        self.files: dict[int, bytes | None] = {}
        self.keys = {KEY}
        self.requests: list[str] = []
        # Answers to give instead of the real ones, by the start of the path.
        self.broken: dict[str, httpx.Response] = {}
        self.old_tokens: set[str] = set()
        self.tokens = 0
        self.wait: asyncio.Event | None = None

    def add(self, id: int, days_ago: float = 1, file: bytes | None = b"make one", **values) -> None:
        start = (datetime.now(UTC) - timedelta(days=days_ago)).replace(microsecond=0)
        if file == b"make one":
            file = zipped(f"{id}_ACTIVITY.fit", make_fit(start=start, minutes=1, serial=id))
        self.files[id] = file
        self.activities.append(
            {
                "activityId": id,
                "activityName": f"Activity {id}",
                "activityType": {"typeKey": "road_biking", "typeId": 10},
                "startTimeGMT": start.strftime("%Y-%m-%d %H:%M:%S"),
                "startTimeLocal": (start + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
                "duration": 3600.5,
                "distance": 20000.0,
                "averageHR": 120.0,
                "somethingNew": {"a": 1},
                **values,
            }
        )
        self.activities.sort(key=lambda activity: activity["startTimeGMT"], reverse=True)

    def downloads(self) -> list[int]:
        return [int(path.rsplit("/", 1)[1]) for path in self.requests if path.startswith("/download-service")]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(path)
        if self.wait:
            await self.wait.wait()
        for start, response in self.broken.items():
            if path.startswith(start):
                return response
        authorization = request.headers["Authorization"]
        if path == garmin_client.TOKEN_PATH:
            if authorization.removeprefix("ApiKey ") not in self.keys:
                return httpx.Response(401)
            self.tokens += 1
            return httpx.Response(200, text=jwt.encode({"n": self.tokens}, "x" * 32) + "\n")
        token = authorization.removeprefix("Bearer ")
        if token in self.old_tokens or not token.startswith("ey"):
            return httpx.Response(401)
        if path == garmin_client.LIST_PATH:
            params = request.url.params
            sport = params["activityType"]
            found = [
                item
                for item in self.activities
                if item["startTimeLocal"][:10] >= params.get("startDate", "")
                and sport == ("running" if "run" in item["activityType"]["typeKey"] else "cycling")
            ]
            offset = int(params["start"])
            return httpx.Response(200, json=found[offset : offset + int(params["limit"])])
        content = self.files[int(path.rsplit("/", 1)[1])]
        return httpx.Response(200, content=content) if content else httpx.Response(404)


@pytest.fixture
def garmin(client, monkeypatch):
    monkeypatch.setattr(garmin_client, "SECONDS_BETWEEN_REQUESTS", 0)
    monkeypatch.setattr(garmin_client, "SECONDS_BEFORE_RETRIES", (0, 0))
    fake = FakeGarmin()
    sync_of(client).transport = httpx.MockTransport(fake)
    return fake


def sync_of(client) -> garmin_sync.Synchroniser:
    return client._transport.app.state.garmin


async def finish(client) -> dict:
    await asyncio.gather(*sync_of(client).tasks.values())
    return (await client.get(URL)).json()


async def connect(client, **values) -> dict:
    response = await client.put(URL, json={"key": KEY, **values})
    assert response.status_code == 200, response.text
    assert response.json()["syncing"]
    return await finish(client)


async def change(sessions, **values) -> None:
    async with sessions() as session:
        await session.execute(update(GarminConnection).values(**values))
        await session.commit()


async def sync_again(client, sessions) -> dict:
    await change(sessions, last_tried_at=datetime.now(UTC) - timedelta(minutes=2))
    response = await client.post(f"{URL}/sync")
    assert response.status_code == 202, response.text
    return await finish(client)


async def get_activities(client) -> list[dict]:
    return (await client.get(ACTIVITIES)).json()["activities"]


async def test_connect_and_sync(client, garmin, sessions, caplog):
    caplog.set_level(logging.DEBUG)
    assert (await client.get(URL)).json()["connected"] is False
    garmin.add(1, days_ago=2)
    garmin.add(2, days_ago=400)
    status = await connect(client, key=f" {KEY}\n", valid_days=90)
    assert (status["activities_added"], status["syncing"], status["importing_history"]) == (2, False, False)
    assert (status["key_days_left"], status["needs_new_key"], status["last_error"]) == (90, False, None)
    assert status["last_worked_at"]

    activities = await get_activities(client)
    assert [(activity["name"], activity["source"], activity["distance"]) for activity in activities] == [
        ("Activity 1", "garmin", 480),
        ("Activity 2", "garmin", 480),
    ]
    assert activities[0]["thumbnail"]
    assert (await client.get(f"{ACTIVITIES}/{activities[0]['id']}/file")).content[8:12] == b".FIT"

    # The key can't be read from the database, the logs or the API.
    async with sessions() as session:
        saved = (await session.scalars(select(GarminConnection))).one()
    assert KEY not in saved.encrypted_key
    assert KEY not in caplog.text
    assert "key" not in status


async def test_only_new_activities_are_downloaded(client, garmin, sessions):
    garmin.add(1)
    await connect(client)
    garmin.add(2, days_ago=20)
    assert (await sync_again(client, sessions))["activities_added"] == 1
    assert (await sync_again(client, sessions))["activities_added"] == 0
    assert garmin.downloads() == [1, 2]


async def test_edits_and_deletions_last(client, garmin, sessions):
    garmin.add(1, days_ago=1)
    garmin.add(2, days_ago=2)
    await connect(client)
    first, second = await get_activities(client)
    await client.patch(f"{ACTIVITIES}/{first['id']}", json={"name": "Mine"})
    await client.delete(f"{ACTIVITIES}/{second['id']}")
    await sync_again(client, sessions)
    assert [activity["name"] for activity in await get_activities(client)] == ["Mine"]


async def test_uploaded_activity_isnt_added_again(client, garmin, sessions):
    garmin.add(1)
    await client.post(f"{ACTIVITIES}/upload", files={"file": ("activity.zip", garmin.files[1])})
    assert (await connect(client))["activities_added"] == 0
    await sync_again(client, sessions)
    assert garmin.downloads() == [1]
    assert len(await get_activities(client)) == 1


@pytest.mark.parametrize("file", [None, b"damaged", zipped("1.gpx", b"<gpx/>")])
async def test_summary_is_used_without_a_good_file(client, garmin, file):
    garmin.add(1, file=file, activityType={"typeKey": "indoor_cycling"})
    garmin.add(2)
    assert (await connect(client))["activities_added"] == 2
    activity = next(activity for activity in await get_activities(client) if activity["name"] == "Activity 1")
    assert (activity["distance"], activity["moving_time"], activity["average_heart_rate"]) == (20000, 3600, 120)
    assert (activity["indoor"], activity["thumbnail"]) == (True, None)


async def test_activity_without_a_time_is_left_out(client, garmin):
    garmin.add(1, file=None, startTimeGMT=None)
    garmin.activities[0]["startTimeLocal"] = "2000-01-01 00:00:00"
    status = await connect(client)
    assert (status["activities_added"], status["last_error"]) == (0, None)


async def test_long_history_carries_on(client, garmin, sessions, monkeypatch):
    monkeypatch.setattr(garmin_sync, "PAGE_SIZE", 4)
    monkeypatch.setattr(garmin_sync, "OVERLAP", 1)
    for id in range(1, 13):
        garmin.add(id, days_ago=100 + id, file=None)
    del garmin.files[9]
    garmin.broken[f"{garmin_client.FILE_PATH}/9"] = httpx.Response(429, headers={"Retry-After": "600"})
    status = await connect(client)
    assert (status["activities_added"], status["importing_history"]) == (8, True)
    assert "slow down" in status["last_error"]

    refused = await client.post(f"{URL}/sync")
    assert refused.status_code == 409
    assert refused.json()["detail"].endswith("Try again in 10 min.")
    assert await sync_of(client).find_due() == []

    garmin.broken.clear()
    garmin.files[9] = None
    await change(sessions, paused_until=None)
    status = await sync_again(client, sessions)
    assert (status["activities_added"], status["importing_history"], status["last_error"]) == (4, False, None)
    assert len(await get_activities(client)) == 12
    # Activities that were already here weren't downloaded again.
    assert sorted(garmin.downloads()) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 10, 11, 12]


async def test_wrong_key_isnt_saved(client, garmin):
    response = await client.put(URL, json={"key": "wrong"})
    assert response.status_code == 422
    assert "didn't accept your key" in response.json()["detail"]
    assert (await client.get(URL)).json()["connected"] is False


@pytest.mark.parametrize("key", ["", " ", "two words", "clé", "a\nb"])
async def test_impossible_key(client, garmin, key):
    response = await client.put(URL, json={"key": key})
    assert response.status_code == 422
    assert "input" not in response.text
    assert garmin.requests == []


async def test_expired_key(client, garmin, sessions):
    await connect(client)
    garmin.keys = {"new"}
    status = await sync_again(client, sessions)
    assert status["needs_new_key"]
    assert "didn't accept your key" in status["last_error"]
    await change(sessions, last_tried_at=None)
    assert await sync_of(client).find_due() == []
    assert (await client.post(f"{URL}/sync")).status_code == 409

    status = await connect(client, key="new")
    assert (status["needs_new_key"], status["last_error"]) == (False, None)


async def test_expired_token_is_replaced(client, garmin):
    garmin.old_tokens.add(jwt.encode({"n": 2}, "x" * 32))
    garmin.add(1)
    assert (await connect(client))["activities_added"] == 1
    assert garmin.tokens == 3


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(418), httpx.Response(200, text="<html>"), httpx.Response(200, json=[{}])],
)
async def test_garmin_has_problems(client, garmin, sessions, response):
    garmin.add(1)
    garmin.broken[garmin_client.LIST_PATH] = response
    status = await connect(client)
    assert (status["last_error"], status["needs_new_key"]) == ("Garmin Connect isn't answering at the moment.", False)
    garmin.broken.clear()
    status = await sync_again(client, sessions)
    assert (status["last_error"], status["activities_added"]) == (None, 1)


async def test_one_bad_activity_doesnt_stop_the_others(client, garmin, sessions, monkeypatch):
    save = garmin_sync.save_activity

    async def fail_once(session, *args, **values):
        if values["garmin_id"] == "2":
            await session.execute(text("SELECT 1 / 0"))
        return await save(session, *args, **values)

    monkeypatch.setattr(garmin_sync, "save_activity", fail_once)
    for id in (1, 2, 3):
        garmin.add(id, days_ago=id)
    status = await connect(client)
    assert (status["activities_added"], status["importing_history"], status["syncing"]) == (2, False, False)
    assert "couldn't be added" in status["last_error"]

    monkeypatch.setattr(garmin_sync, "save_activity", save)
    status = await sync_again(client, sessions)
    assert (status["activities_added"], status["last_error"]) == (1, None)


async def test_activities_that_cant_be_added_are_downloaded_once(client, garmin, sessions):
    garmin.add(1)
    garmin.add(2, file=garmin.files[1])
    garmin.add(3, file=None, startTimeGMT="2000-01-01 00:00:00")
    garmin.activities[-1].update(startTimeGMT=None, startTimeLocal="2099-01-01 00:00:00")
    assert (await connect(client))["activities_added"] == 1
    assert (await sync_again(client, sessions))["activities_added"] == 0
    assert sorted(garmin.downloads()) == [1, 2, 3]


async def test_name_that_cant_be_saved(client, garmin):
    garmin.add(1, activityName="Lunch\0 ride")
    garmin.add(2, activityName=" ", days_ago=2)
    await connect(client)
    first, second = await get_activities(client)
    assert first["name"] == "Lunch ride"
    assert second["name"].endswith(" ride")


async def test_blocked_by_a_web_page(client, garmin, sessions):
    await connect(client)
    page = httpx.Response(403, html="<p>Checking your browser</p>")
    garmin.broken["/"] = page
    assert (await sync_again(client, sessions))["needs_new_key"] is False
    garmin.broken["/"] = httpx.Response(403, json={})
    assert (await sync_again(client, sessions))["needs_new_key"] is True


async def test_sync_now_during_a_sync_and_too_soon(client, garmin, sessions):
    await connect(client)
    response = await client.post(f"{URL}/sync")
    assert (response.status_code, response.json()["detail"][:33]) == (409, "The app checked less than a minut")

    await change(sessions, last_tried_at=datetime.now(UTC) - timedelta(minutes=2))
    garmin.wait = asyncio.Event()
    responses = [await client.post(f"{URL}/sync") for _ in range(3)]
    assert [(response.status_code, response.json()["syncing"]) for response in responses] == [(202, True)] * 3
    garmin.wait.set()
    before = garmin.tokens
    await finish(client)
    assert garmin.tokens == before + 1


async def test_who_is_due(client, garmin, sessions):
    sync = sync_of(client)
    await connect(client)
    assert await sync.find_due() == []
    await change(sessions, last_tried_at=datetime.now(UTC) - timedelta(minutes=29))
    assert await sync.find_due() == []
    await change(sessions, last_tried_at=datetime.now(UTC) - timedelta(minutes=31))
    assert len(await sync.find_due()) == 1


async def test_it_runs_by_itself(client, garmin, sessions):
    await connect(client)
    garmin.add(1)
    await change(sessions, last_tried_at=datetime.now(UTC) - timedelta(hours=1))
    loop = asyncio.create_task(sync_of(client).run_forever())
    async with asyncio.timeout(10):
        while not await get_activities(client):  # noqa: ASYNC110
            await asyncio.sleep(0.05)
    loop.cancel()
    await asyncio.wait([loop])
    assert sync_of(client).tasks == {}


async def test_disconnect_during_a_sync(client, garmin, sessions):
    garmin.add(1)
    await connect(client)
    await change(sessions, last_tried_at=None)
    garmin.wait = asyncio.Event()
    await client.post(f"{URL}/sync")
    response = await client.delete(URL)
    assert (response.status_code, response.json()["connected"]) == (200, False)
    assert sync_of(client).tasks == {}
    assert len(await get_activities(client)) == 1
    assert (await client.post(f"{URL}/sync")).status_code == 409


async def test_users_have_their_own_connections(client, garmin, make_client):
    garmin.add(1)
    await connect(client)
    other = make_client(dev_user_email="other@example.com")
    assert (await other.get(URL)).json()["connected"] is False
    assert await get_activities(other) == []


def test_changed_secret_key():
    encrypted = KeyBox("a" * 32).encrypt(KEY)
    assert KeyBox("a" * 32).decrypt(encrypted) == KEY
    with pytest.raises(KeyUnreadable):
        KeyBox("b" * 32).decrypt(encrypted)


@pytest.mark.parametrize(
    ("header", "expected"), [("120", 120), ("1", 60), ("9999999", 86400), (None, 900), ("Wed", 900)]
)
def test_pauses(header, expected):
    assert garmin_client.read_pause(header) == expected


async def test_runs_from_a_watch(client, garmin):
    garmin.add(1, days_ago=1, activityType={"typeKey": "trail_running"}, file=None)
    garmin.add(2, days_ago=2)
    start = (datetime.now(UTC) - timedelta(days=400)).replace(microsecond=0)
    file = zipped("3.fit", make_fit(start=start, minutes=1, sport=RUNNING, sub_sport=None))
    garmin.add(3, days_ago=400, activityType={"typeKey": "running"}, file=file)
    assert (await connect(client))["activities_added"] == 3
    activities = await get_activities(client)
    assert [activity["sport"] for activity in activities] == ["running", "cycling", "running"]


async def test_a_new_sport_gets_its_history(client, garmin, sessions):
    garmin.add(1, days_ago=400)
    await connect(client)
    # As it was before the app knew about running.
    await change(sessions, history={"cycling": None})
    garmin.add(2, days_ago=500, activityType={"typeKey": "running"})
    assert (await client.get(URL)).json()["importing_history"] is True
    status = await sync_again(client, sessions)
    assert (status["activities_added"], status["importing_history"]) == (1, False)
    assert garmin.downloads() == [1, 2]
