import pytest

from tests.test_activities import URL as ACTIVITIES
from tests.test_activities import add, upload

URL = "/api/v1/bikes"


async def add_bike(client, name="Road", **values):
    response = await client.post(URL, json={"name": name, **values})
    assert response.status_code == 201, response.text
    return response.json()["bikes"][-1]


async def add_part(client, bike, **values):
    part = {"name": "Chain", "since": "2026-06-05", "every": 30000, **values}
    response = await client.post(f"{URL}/{bike['id']}/parts", json=part)
    assert response.status_code == 201, response.text
    return next(item for item in response.json()["bikes"] if item["id"] == bike["id"])["parts"][-1]


async def get(client):
    return (await client.get(URL)).json()


async def test_new_rides_get_the_default_bike(client):
    bike = await add_bike(client, distance_before=500)
    other = await add_bike(client, "Gravel")
    assert (bike["is_default"], other["is_default"]) == (True, False)
    assert (await add(client))["bike_id"] == bike["id"]
    assert (await add(client, indoor=True))["bike_id"] is None

    await client.patch(f"{URL}/{other['id']}", json={"is_default": True})
    uploaded = (await upload(client)).json()
    assert uploaded["bike_id"] == other["id"]
    first, second = (await get(client))["bikes"]
    assert (first["distance"], first["rides"], first["is_default"]) == (20500, 1, False)
    assert (second["distance"], second["rides"], second["is_default"]) == (uploaded["distance"], 1, True)


async def test_part_distance_starts_on_its_day(client):
    bike = await add_bike(client)
    for day, distance in ((4, 1000), (5, 2000), (6, None), (7, 4000)):
        await add(client, local_start=f"2026-06-0{day}T00:00:00", distance=distance)
    part = await add_part(client, bike)
    assert part["distance"] == 6000
    done = await client.patch(f"{URL}/parts/{part['id']}", json={"since": "2026-06-07"})
    (changed,) = done.json()["bikes"][0]["parts"]
    assert changed == {**part, "since": "2026-06-07", "distance": 4000}
    await add_part(client, bike, name="Tyres", every=None)
    assert (await get(client))["bikes"][0]["distance"] == 7000


async def test_give_a_bike_the_rides_without_one(client):
    await add(client)
    await add(client, indoor=True)
    bike = await add_bike(client)
    assert (await get(client))["rides_without_bike"] == 1
    result = (await client.post(f"{URL}/{bike['id']}/rides")).json()
    assert (result["rides_without_bike"], result["bikes"][0]["rides"]) == (0, 1)


async def test_change_a_rides_bike(client):
    bike = await add_bike(client)
    ride = await add(client)
    url = f"{ACTIVITIES}/{ride['id']}"
    assert (await client.patch(url, json={"bike_id": None})).json()["bike_id"] is None
    assert (await client.patch(url, json={"bike_id": bike["id"]})).json()["bike_id"] == bike["id"]
    assert (await client.patch(url, json={"name": "New"})).json()["bike_id"] == bike["id"]
    recorded = (await upload(client)).json()
    assert (await client.patch(f"{ACTIVITIES}/{recorded['id']}", json={"bike_id": None})).json()["bike_id"] is None


async def test_deleting_a_bike_keeps_its_rides(client):
    bike = await add_bike(client)
    await add_part(client, bike)
    ride = await add(client)
    assert (await client.delete(f"{URL}/{bike['id']}")).json()["bikes"] == []
    assert (await client.get(f"{ACTIVITIES}/{ride['id']}")).json()["bike_id"] is None


async def test_bikes_are_private(client, make_client):
    bike = await add_bike(client)
    part = await add_part(client, bike)
    await add(client)
    other = make_client(dev_user_email="other@example.com")
    assert await get(other) == {"bikes": [], "rides_without_bike": 0}
    url = f"{URL}/{bike['id']}"
    responses = [
        await other.patch(url, json={"name": "Mine"}),
        await other.delete(url),
        await other.post(f"{url}/rides"),
        await other.post(f"{url}/parts", json={"name": "Chain", "since": "2026-06-05"}),
        await other.patch(f"{URL}/parts/{part['id']}", json={"name": "Mine"}),
        await other.delete(f"{URL}/parts/{part['id']}"),
        await other.patch(f"{ACTIVITIES}/{(await add(other))['id']}", json={"bike_id": bike["id"]}),
    ]
    assert [response.status_code for response in responses] == [404] * 7
    assert (await get(client))["bikes"][0]["parts"] == [{**part, "distance": 20000}]


@pytest.mark.parametrize("values", [{"name": " "}, {"every": 0}, {"since": "soon"}, {"bike_id": None}])
async def test_bad_part(client, values):
    bike = await add_bike(client)
    part = {"name": "Chain", "since": "2026-06-05", **values}
    assert (await client.post(f"{URL}/{bike['id']}/parts", json=part)).status_code == 422


async def test_runs_have_no_bike(client):
    bike = await add_bike(client)
    run = await add(client, sport="running")
    assert run["bike_id"] is None
    url = f"{ACTIVITIES}/{run['id']}"
    assert (await client.patch(url, json={"bike_id": bike["id"]})).json()["bike_id"] is None
    assert (await get(client))["rides_without_bike"] == 0
    ride = await add(client)
    url = f"{ACTIVITIES}/{ride['id']}"
    assert (await client.patch(url, json={"sport": "running"})).json()["bike_id"] is None
