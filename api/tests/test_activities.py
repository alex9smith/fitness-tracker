import io
import zipfile
from uuid import uuid4

import pytest
from anyio import BrokenWorkerProcess, to_process
from sqlalchemy import update

from app.activities import service
from app.activities.models import ActivityStreams
from tests.fit_files import INDOOR_CYCLING, RUNNING, SWIMMING, make_fit
from tests.test_fit import zipped

URL = "/api/v1/activities"
MANUAL = {"sport": "cycling", "local_start": "2026-06-10T18:00:00", "moving_time": 3600, "distance": 20000}


async def upload(client, data=None, **values):
    data = make_fit(minutes=1, **values) if data is None else data
    return await client.post(f"{URL}/upload", files={"file": ("activity.fit", data)})


async def add(client, **values):
    response = await client.post(URL, json={**MANUAL, "allow_overlap": True, **values})
    assert response.status_code == 201, response.text
    return response.json()


async def test_upload(client):
    data = make_fit()
    response = await upload(client, data)
    assert response.status_code == 201
    activity = response.json()
    assert (activity["name"], activity["source"], activity["distance"]) == ("Morning ride", "upload", 4800)
    assert (activity["started_at"], activity["local_start"]) == ("2026-06-10T07:30:00Z", "2026-06-10T08:30:00")
    assert (await client.get(f"{URL}/{activity['id']}")).json() == activity
    file = await client.get(f"{URL}/{activity['id']}/file")
    assert file.content == data
    assert "attachment" in file.headers["content-disposition"]


async def test_upload_zip(client):
    activity = (await upload(client, zipped("1.fit", make_fit(sub_sport=INDOOR_CYCLING, gps=False)))).json()
    assert (activity["name"], activity["indoor"], activity["thumbnail"]) == ("Indoor ride", True, None)


async def test_same_activity_twice(client, make_client):
    assert (await upload(client)).status_code == 201
    again = await upload(client, heart_rate=False)
    assert (again.status_code, again.json()["detail"]) == (422, "You already have that activity.")
    # Someone else can have the same activity.
    assert (await upload(make_client(dev_user_email="other@example.com"))).status_code == 201


@pytest.mark.parametrize("data", [b"", b"nonsense", make_fit(sport=SWIMMING)])
async def test_bad_upload(client, data):
    response = await upload(client, data)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert (await client.get(URL)).json()["activities"] == []


async def test_add_by_hand(client):
    await client.patch("/api/v1/me", json={"timezone": "America/New_York"})
    activity = await add(client, notes="Windy")
    assert (activity["name"], activity["source"], activity["notes"]) == ("Evening ride", "manual", "Windy")
    assert (activity["started_at"], activity["local_start"]) == ("2026-06-10T22:00:00Z", "2026-06-10T18:00:00")
    assert activity["average_speed"] == pytest.approx(20000 / 3600)
    assert (await client.get(f"{URL}/{activity['id']}/file")).status_code == 404


async def test_add_without_a_distance(client):
    activity = await add(client, distance=None, indoor=True, name=" Spin class ")
    assert (activity["name"], activity["distance"], activity["average_speed"]) == ("Spin class", None, None)


async def test_add_at_the_same_time(client):
    await add(client, name="Commute")
    later = {**MANUAL, "local_start": "2026-06-10T18:59:00"}
    response = await client.post(URL, json=later)
    assert (response.status_code, response.json()["detail"]) == (
        409,
        "You already have an activity at that time: Commute",
    )
    assert (await client.post(URL, json={**MANUAL, "local_start": "2026-06-10T19:00:00"})).status_code == 201
    assert (await client.post(URL, json={**later, "allow_overlap": True})).status_code == 201


@pytest.mark.parametrize(
    "values",
    [
        {"moving_time": 0},
        {"distance": -1},
        {"distance": 0},
        {"local_start": "2026-06-10T18:00:00Z"},
        {"local_start": "0001-01-01T00:00:00"},
        {"average_heart_rate": 900},
        {"name": " "},
        {"name": "a\0b"},
        {"notes": "a\0b"},
        {"source": "garmin"},
        {"sport": "swimming"},
        {"sport": None},
    ],
)
async def test_bad_activity(client, values):
    assert (await client.post(URL, json={**MANUAL, **values})).status_code == 422


async def test_change_an_activity_added_by_hand(client):
    url = f"{URL}/{(await add(client))['id']}"
    activity = (await client.patch(url, json={"distance": None, "local_start": "2026-07-01T09:00:00"})).json()
    assert (activity["distance"], activity["average_speed"], activity["started_at"]) == (
        None,
        None,
        "2026-07-01T09:00:00Z",
    )
    activity = (await client.patch(url, json={"moving_time": 1800, "distance": 9000})).json()
    assert (activity["duration"], activity["average_speed"], activity["name"]) == (1800, 5, "Evening ride")
    assert (await client.patch(url, json={"moving_time": None})).status_code == 422


async def test_editing_after_changing_timezone_keeps_the_start(client):
    activity = await add(client)
    await client.patch("/api/v1/me", json={"timezone": "America/New_York"})
    url = f"{URL}/{activity['id']}"
    changed = (await client.patch(url, json={"name": "New", "local_start": activity["local_start"]})).json()
    assert changed["started_at"] == activity["started_at"]


async def test_half_a_character(client):
    body = b'{"local_start": "2026-06-10T18:00:00", "moving_time": 60, "name": "\\ud800"}'
    response = await client.post(URL, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


@pytest.mark.parametrize("error", [TimeoutError, BrokenWorkerProcess])
async def test_file_that_breaks_the_reader(client, monkeypatch, error):
    async def fail(*_, **__):
        raise error

    monkeypatch.setattr(to_process, "run_sync", fail)
    assert "couldn't be read" in (await upload(client)).json()["detail"]


async def test_sensor_that_only_worked_for_a_moment(client, sessions):
    activity_id = (await upload(client)).json()["id"]
    async with sessions() as session:
        await session.execute(update(ActivityStreams).values(time=[0, 1, 2], heart_rate=[None, 90, None]))
        await session.commit()
    monkeypatched = service.RECORDING_POINTS
    service.RECORDING_POINTS = 2
    try:
        recording = (await client.get(f"{URL}/{activity_id}/recording")).json()
    finally:
        service.RECORDING_POINTS = monkeypatched
    assert (recording["time"], recording["heart_rate"]) == ([0, 2], None)


async def test_change_a_recorded_activity(client):
    url = f"{URL}/{(await upload(client)).json()['id']}"
    activity = (await client.patch(url, json={"name": "Hills", "notes": "Steep", "indoor": True})).json()
    assert (activity["name"], activity["notes"], activity["indoor"]) == ("Hills", "Steep", True)
    assert (await client.patch(url, json={"distance": 5})).status_code == 422
    assert (await client.patch(url, json={"name": ""})).status_code == 422


async def test_delete(client):
    url = f"{URL}/{(await upload(client)).json()['id']}"
    assert (await client.delete(url)).status_code == 204
    assert (await client.get(url)).status_code == 404
    assert (await upload(client)).status_code == 201


async def test_recording(client):
    activity_id = (await upload(client, make_fit(minutes=60))).json()["id"]
    recording = (await client.get(f"{URL}/{activity_id}/recording")).json()
    # 3601 seconds, so every second one is left out.
    assert recording["time"] == list(range(0, 3601, 2))
    assert recording.pop("zones") == []
    assert {len(values) for values in recording.values()} == {1801}
    manual = (await client.get(f"{URL}/{(await add(client))['id']}/recording")).json()
    assert (manual["time"], manual["speed"]) == ([], None)


async def test_pages(client, monkeypatch):
    monkeypatch.setattr(service, "PAGE_SIZE", 2)
    # Two at the same time, so that the order also depends on the ID.
    for day in (1, 2, 2, 3, 4):
        await add(client, local_start=f"2026-06-0{day}T10:00:00", indoor=day == 3)
    found, before = [], None
    for expected in (2, 2, 1):
        page = (await client.get(URL, params={"before": before} if before else {})).json()
        assert len(page["activities"]) == expected
        found += page["activities"]
        before = page["next"]
    assert before is None
    assert [activity["local_start"][8:10] for activity in found] == ["04", "03", "02", "02", "01"]
    assert len({activity["id"] for activity in found}) == 5
    indoor = (await client.get(URL, params={"indoor": True})).json()
    assert ([activity["local_start"][8:10] for activity in indoor["activities"]], indoor["next"]) == (["03"], None)


async def test_months(client):
    # Just before midnight in New York, which is already July in UTC.
    await client.patch("/api/v1/me", json={"timezone": "America/New_York"})
    await add(client, local_start="2026-06-30T23:30:00")
    await client.patch("/api/v1/me", json={"timezone": "Europe/London"})
    await add(client, local_start="2026-06-01T00:00:00", distance=None)
    await add(client, local_start="2026-08-01T10:00:00", indoor=True)
    await add(client, sport="running", local_start="2026-08-02T10:00:00", distance=5000)
    rides = {"sport": "cycling", "activities": 2, "distance": 20000, "moving_time": 7200}
    june = {"month": "2026-06-01T00:00:00", "sports": [rides]}
    indoor = {"sport": "cycling", "activities": 1, "distance": 20000, "moving_time": 3600}
    runs = {"sport": "running", "activities": 1, "distance": 5000, "moving_time": 3600}
    august = {"month": "2026-08-01T00:00:00", "sports": [indoor, runs]}
    assert (await client.get(f"{URL}/months")).json() == [august, june]
    assert (await client.get(f"{URL}/months", params={"indoor": True})).json() == [{**august, "sports": [indoor]}]
    assert (await client.get(f"{URL}/months", params={"sport": "running"})).json() == [{**august, "sports": [runs]}]


async def test_other_users_activities_dont_exist(client, make_client):
    activity_id = (await upload(client)).json()["id"]
    other = make_client(dev_user_email="other@example.com")
    for missing, user in [(activity_id, other), (uuid4(), client)]:
        url = f"{URL}/{missing}"
        responses = [
            await user.get(url),
            await user.get(f"{url}/file"),
            await user.get(f"{url}/recording"),
            await user.patch(url, json={"name": "Mine"}),
            await user.delete(url),
            await user.get(URL, params={"before": str(missing)}),
        ]
        assert [response.status_code for response in responses] == [404] * 6
    assert (await other.get(URL)).json() == {"activities": [], "next": None}
    assert (await other.get(f"{URL}/months")).json() == []
    assert (await client.get(f"{URL}/{activity_id}")).json()["name"] == "Morning ride"


async def test_damaged_zip(client):
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("activity.fit", bytes(10_000))
    data = bytearray(packed.getvalue())
    start = 30 + len("activity.fit")
    data[start : start + 4] = b"\xff\xff\xff\xff"
    response = await client.post(f"{URL}/upload", files={"file": ("activity.zip", bytes(data))})
    assert response.status_code == 422


async def test_runs(client):
    run = (await upload(client, sport=RUNNING, sub_sport=None)).json()
    assert (run["sport"], run["name"], run["average_cadence"]) == ("running", "Morning run", 85)
    assert (await client.get(f"{URL}/sports")).json() == ["running"]
    await add(client, local_start="2026-07-01T10:00:00")
    assert (await client.get(f"{URL}/sports")).json() == ["cycling", "running"]
    assert (await add(client, sport="running", indoor=True))["name"] == "Indoor run"
    page = (await client.get(URL, params={"sport": "running", "indoor": False})).json()
    assert [item["id"] for item in page["activities"]] == [run["id"]]
    assert (await client.get(URL, params={"sport": "chess"})).status_code == 422


async def test_change_the_sport(client):
    url = f"{URL}/{(await add(client))['id']}"
    assert (await client.patch(url, json={"sport": "running"})).json()["sport"] == "running"
    assert (await client.patch(url, json={"sport": None})).status_code == 422
