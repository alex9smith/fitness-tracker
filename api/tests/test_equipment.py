import pytest

from tests.test_activities import URL as ACTIVITIES
from tests.test_activities import add, upload

URL = "/api/v1/equipment"


async def add_item(client, name="Road", kind="bike", **values):
    response = await client.post(URL, json={"kind": kind, "name": name, **values})
    assert response.status_code == 201, response.text
    return response.json()["equipment"][-1]


async def add_part(client, bike, **values):
    part = {"name": "Chain", "since": "2026-06-05", "every": 30000, **values}
    response = await client.post(f"{URL}/{bike['id']}/parts", json=part)
    assert response.status_code == 201, response.text
    return next(item for item in response.json()["equipment"] if item["id"] == bike["id"])["parts"][-1]


async def get(client):
    return (await client.get(URL)).json()


async def test_new_rides_get_the_default_bike(client):
    bike = await add_item(client, distance_before=500)
    other = await add_item(client, "Gravel")
    assert (bike["is_default"], other["is_default"]) == (True, False)
    assert (await add(client))["equipment_id"] == bike["id"]
    assert (await add(client, indoor=True))["equipment_id"] is None

    await client.patch(f"{URL}/{other['id']}", json={"is_default": True})
    uploaded = (await upload(client)).json()
    assert uploaded["equipment_id"] == other["id"]
    first, second = (await get(client))["equipment"]
    assert (first["distance"], first["activities"], first["is_default"]) == (20500, 1, False)
    assert (second["distance"], second["activities"], second["is_default"]) == (uploaded["distance"], 1, True)


async def test_part_distance_starts_on_its_day(client):
    bike = await add_item(client)
    for day, distance in ((4, 1000), (5, 2000), (6, None), (7, 4000)):
        await add(client, local_start=f"2026-06-0{day}T00:00:00", distance=distance)
    part = await add_part(client, bike)
    assert part["distance"] == 6000
    done = await client.patch(f"{URL}/parts/{part['id']}", json={"since": "2026-06-07"})
    (changed,) = done.json()["equipment"][0]["parts"]
    assert changed == {**part, "since": "2026-06-07", "distance": 4000}
    await add_part(client, bike, name="Tyres", every=None)
    assert (await get(client))["equipment"][0]["distance"] == 7000


async def test_give_a_bike_the_rides_without_one(client):
    await add(client)
    await add(client, indoor=True)
    bike = await add_item(client)
    assert (await get(client))["without"]["bike"] == 1
    result = (await client.post(f"{URL}/{bike['id']}/activities", json={})).json()
    assert (result["without"]["bike"], result["equipment"][0]["activities"]) == (0, 1)


async def test_change_a_rides_bike(client):
    bike = await add_item(client)
    ride = await add(client)
    url = f"{ACTIVITIES}/{ride['id']}"
    assert (await client.patch(url, json={"equipment_id": None})).json()["equipment_id"] is None
    assert (await client.patch(url, json={"equipment_id": bike["id"]})).json()["equipment_id"] == bike["id"]
    assert (await client.patch(url, json={"name": "New"})).json()["equipment_id"] == bike["id"]
    recorded = (await upload(client)).json()
    assert (await client.patch(f"{ACTIVITIES}/{recorded['id']}", json={"equipment_id": None})).json()[
        "equipment_id"
    ] is None


async def test_deleting_a_bike_keeps_its_rides(client):
    bike = await add_item(client)
    await add_part(client, bike)
    ride = await add(client)
    assert (await client.delete(f"{URL}/{bike['id']}")).json()["equipment"] == []
    assert (await client.get(f"{ACTIVITIES}/{ride['id']}")).json()["equipment_id"] is None


async def test_bikes_are_private(client, make_client):
    bike = await add_item(client)
    part = await add_part(client, bike)
    await add(client)
    other = make_client(dev_user_email="other@example.com")
    assert await get(other) == {"equipment": [], "without": {"bike": 0, "shoes": 0}}
    url = f"{URL}/{bike['id']}"
    responses = [
        await other.patch(url, json={"name": "Mine"}),
        await other.delete(url),
        await other.post(f"{url}/activities", json={}),
        await other.post(f"{url}/parts", json={"name": "Chain", "since": "2026-06-05"}),
        await other.patch(f"{URL}/parts/{part['id']}", json={"name": "Mine"}),
        await other.delete(f"{URL}/parts/{part['id']}"),
        await other.patch(f"{ACTIVITIES}/{(await add(other))['id']}", json={"equipment_id": bike["id"]}),
    ]
    assert [response.status_code for response in responses] == [404] * 7
    assert (await get(client))["equipment"][0]["parts"] == [{**part, "distance": 20000}]


@pytest.mark.parametrize("values", [{"name": " "}, {"every": 0}, {"since": "soon"}, {"equipment_id": None}])
async def test_bad_part(client, values):
    bike = await add_item(client)
    part = {"name": "Chain", "since": "2026-06-05", **values}
    assert (await client.post(f"{URL}/{bike['id']}/parts", json=part)).status_code == 422


async def test_equipment_fits_the_sport(client):
    bike, shoes = await add_item(client), await add_item(client, "Fast", "shoes")
    ride, run = await add(client), await add(client, sport="running")
    assert (ride["equipment_id"], run["equipment_id"]) == (bike["id"], shoes["id"])
    # A treadmill wears shoes out too.
    assert (await add(client, sport="running", indoor=True))["equipment_id"] == shoes["id"]

    async def change(activity, **values):
        response = await client.patch(f"{ACTIVITIES}/{activity['id']}", json=values)
        assert response.status_code == 200
        return response.json()["equipment_id"]

    assert await change(run, equipment_id=bike["id"]) is None
    assert await change(ride, sport="running") is None
    assert await change(ride, sport="cycling", equipment_id=bike["id"]) == bike["id"]
    assert await change(ride, sport="running", equipment_id=shoes["id"]) == shoes["id"]


async def test_replacing_shoes(client):
    old = await add_item(client, "Old", "shoes", replace_after=500_000, distance_before=100)
    assert (old["replace_after"], old["distance"], old["is_default"]) == (500_000, 100, True)
    run = await add(client, sport="running", distance=5000)
    retired = (await client.patch(f"{URL}/{old['id']}", json={"is_retired": True})).json()["equipment"][0]
    assert (retired["is_retired"], retired["is_default"], retired["distance"]) == (True, False, 5100)
    assert (await client.get(f"{ACTIVITIES}/{run['id']}")).json()["equipment_id"] == old["id"]
    assert (await add(client, sport="running"))["equipment_id"] is None

    # The next pair takes over, and retired ones are last.
    await add_item(client, "New", "shoes")
    new, last = (await get(client))["equipment"]
    assert (new["name"], new["is_default"], last["name"]) == ("New", True, "Old")
    used = (await client.patch(f"{URL}/{old['id']}", json={"is_default": True})).json()["equipment"]
    assert [(item["name"], item["is_default"], item["is_retired"]) for item in used] == [
        ("Old", True, False),
        ("New", False, False),
    ]


async def test_give_shoes_the_runs_since_a_day(client):
    for day in (4, 5, 6):
        await add(client, sport="running", local_start=f"2026-06-0{day}T00:00:00", indoor=day == 6)
    await add(client)
    shoes = await add_item(client, "Fast", "shoes")
    assert (await get(client))["without"] == {"bike": 1, "shoes": 3}
    result = (await client.post(f"{URL}/{shoes['id']}/activities", json={"since": "2026-06-05"})).json()
    assert (result["equipment"][0]["activities"], result["without"]) == (2, {"bike": 1, "shoes": 1})


@pytest.mark.parametrize("values", [{"kind": "skis"}, {"replace_after": 0}, {"name": ""}])
async def test_bad_item(client, values):
    assert (await client.post(URL, json={"kind": "shoes", "name": "Fast", **values})).status_code == 422
