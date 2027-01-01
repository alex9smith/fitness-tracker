import json
import xml.etree.ElementTree as ET

import httpx
import pytest

from app.path import encode, metres_between
from tests.test_activities import MANUAL, add, upload
from tests.test_activities import URL as ACTIVITIES

URL = "/api/v1/routes"
# About 1.1 km apart, going north.
PLACES = [{"latitude": 50 + index / 100, "longitude": -20.0} for index in range(4)]


class FakeValhalla:
    """Goes straight from place to place, climbing 1 metre in every 30."""

    def __init__(self):
        self.requests = []
        self.answer = None
        self.has_elevation = True

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(json.loads(request.content))
        if self.answer:
            return self.answer
        places = [(place["lat"], place["lon"]) for place in self.requests[-1]["locations"]]
        legs = [self.make_leg(*pair) for pair in zip(places, places[1:], strict=False)]
        return httpx.Response(200, json={"trip": {"legs": legs}})

    def make_leg(self, start, end):
        length = metres_between(*start, *end)
        # Six decimal places instead of five.
        leg = {"shape": encode([[value * 10 for value in point] for point in (start, end)])}
        if self.has_elevation:
            leg |= {"elevation": [float(index) for index in range(int(length / 30) + 2)], "elevation_interval": 30.0}
        return {**leg, "summary": {"length": length / 1000}}


@pytest.fixture
def valhalla(client):
    fake = FakeValhalla()
    service = client._transport.app.state.planner.valhalla
    service.transport, service.gap = httpx.MockTransport(fake), 0
    return fake


async def plan(client, places=PLACES[:2], sport="running"):
    return await client.post(f"{URL}/plan", json={"sport": sport, "waypoints": places})


async def add_route(client, **values):
    response = await client.post(URL, json={"name": "Coast", "sport": "running", "waypoints": PLACES[:3], **values})
    assert response.status_code == 201, response.text
    return response.json()


async def test_plan(client, valhalla):
    answer = (await plan(client, PLACES[:3])).json()
    assert answer["distance"] == pytest.approx(2224, abs=1)
    # Each leg climbs 37 metres, and the second starts back at 0.
    assert answer["ascent"] == pytest.approx(72, abs=3)
    assert answer["descent"] == pytest.approx(36, abs=3)
    first, second = answer["legs"]
    assert first[0] == [50, -20, 0]
    assert first[-1][:2] == second[0][:2] == [50.01, -20]
    # The straight line is split, so that the climb in the middle shows.
    assert first[len(first) // 2][2] == pytest.approx(18, abs=2)
    assert valhalla.requests[0]["costing"] == "pedestrian"
    await plan(client, sport="cycling")
    assert valhalla.requests[-1]["costing"] == "bicycle"


async def test_plan_without_elevation(client, valhalla):
    valhalla.has_elevation = False
    answer = (await plan(client)).json()
    assert answer["ascent"] is answer["descent"] is None
    assert answer["distance"] > 1000
    assert {point[2] for point in answer["legs"][0]} == {None}


async def test_plan_only_asks_for_what_changed(client, valhalla):
    await plan(client, PLACES[:3])
    await plan(client, PLACES[:3])
    assert len(valhalla.requests) == 1
    await plan(client, [*PLACES[:3], PLACES[0]])
    assert [place["lat"] for place in valhalla.requests[1]["locations"]] == [50.02, 50.0]
    # Both sides of a waypoint that moved, in one request.
    moved = {"latitude": 50.011, "longitude": -20.001}
    await plan(client, [PLACES[0], moved, PLACES[2], PLACES[0]])
    assert [place["lat"] for place in valhalla.requests[2]["locations"]] == [50.0, 50.011, 50.02]
    assert len(valhalla.requests) == 3


async def test_long_route_is_split(client, valhalla):
    """The service has a limit for the distance and the number of places in one request."""
    places = [{"latitude": 50 + index, "longitude": -20} for index in range(4)]
    answer = (await plan(client, places)).json()
    assert [len(request["locations"]) for request in valhalla.requests] == [2, 2, 2]
    assert len(answer["legs"]) == 3
    places = [{"latitude": 40 + index / 1000, "longitude": -20} for index in range(45)]
    assert len((await plan(client, places)).json()["legs"]) == 44
    assert [len(request["locations"]) for request in valhalla.requests[3:]] == [20, 20, 7]
    places = [{"latitude": latitude, "longitude": -20} for latitude in (40, 41) * 6]
    assert (await plan(client, places)).json()["detail"] == "That route is too long."


@pytest.mark.parametrize(
    ("answer", "status", "message"),
    [
        (httpx.Response(400, json={"error_code": 171}), 422, "no way to get there"),
        (httpx.Response(400, json={"error_code": 442}), 422, "no way to get there"),
        (httpx.Response(400, json={"error_code": 154}), 422, "too far apart"),
        (httpx.Response(400, json={"error_code": 1}), 503, "didn't work"),
        (httpx.Response(400, json=[]), 503, "didn't work"),
        (httpx.Response(200, json={"trip": {"legs": []}}), 503, "didn't work"),
        (httpx.Response(200, text="<html>"), 503, "didn't work"),
        (httpx.Response(429), 503, "busy"),
        (httpx.Response(502), 503, "isn't answering"),
    ],
)
async def test_problems(client, valhalla, answer, status, message):
    valhalla.answer = answer
    response = await plan(client)
    assert response.status_code == status
    assert message in response.json()["detail"]
    # It wasn't remembered.
    valhalla.answer = None
    assert (await plan(client)).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"waypoints": PLACES[:1]},
        {"waypoints": PLACES[:2] * 51},
        {"waypoints": [PLACES[0], {"latitude": 99, "longitude": 0}]},
        {"sport": "swimming"},
        {"name": " "},
        {"name": "a\0"},
        {"legs": []},
    ],
)
async def test_bad_route(client, valhalla, changes):
    new = {"name": "Coast", "sport": "running", "waypoints": PLACES[:2], **changes}
    assert (await client.post(URL, json=new)).status_code == 422
    assert valhalla.requests == []


async def test_save_and_change(client, valhalla):
    places = [{**PLACES[0], "name": "Home"}, PLACES[1]]
    route = await add_route(client, waypoints=places)
    assert [place["name"] for place in route["waypoints"]] == ["Home", ""]
    assert route["thumbnail"][0] == [50, -20]
    assert (await client.get(f"{URL}/{route['id']}")).json() == route
    other = await add_route(client, name="Other")
    listed = (await client.get(URL)).json()
    assert [item["name"] for item in listed] == ["Other", "Coast"]
    assert "legs" not in listed[0]

    changes = {"name": "Longer", "sport": "cycling", "waypoints": PLACES[:3]}
    changed = (await client.put(f"{URL}/{route['id']}", json=changes)).json()
    assert changed["distance"] > route["distance"] * 1.9
    assert [item["name"] for item in (await client.get(URL)).json()] == ["Longer", "Other"]
    assert (await client.delete(f"{URL}/{other['id']}")).status_code == 204
    assert len((await client.get(URL)).json()) == 1


async def test_opening_a_route_keeps_its_way(client, make_client, valhalla):
    """After a restart, only the part that changes is planned again."""
    route = await add_route(client)
    restarted = make_client()
    planner = restarted._transport.app.state.planner
    planner.valhalla.transport, planner.valhalla.gap = httpx.MockTransport(valhalla), 0
    await restarted.get(f"{URL}/{route['id']}")
    answer = (await plan(restarted, PLACES)).json()
    assert answer["legs"][:2] == route["legs"]
    assert len(valhalla.requests[-1]["locations"]) == 2


async def test_forgets_the_oldest(client, valhalla, monkeypatch):
    monkeypatch.setattr("app.routes.planner.MOST_REMEMBERED_POINTS", 40)
    await plan(client, PLACES[:3])
    planner = client._transport.app.state.planner
    assert planner.size == sum(len(leg) for leg in planner.remembered.values()) <= 40
    assert len(planner.remembered) == 1


async def test_gpx(client, valhalla):
    route = await add_route(client, name="Café & <back>/\x01")
    response = await client.get(f"{URL}/{route['id']}/gpx")
    assert response.headers["content-disposition"].endswith("filename*=UTF-8''Caf%C3%A9%20%20back.gpx")
    root = ET.fromstring(response.content)
    spaces = {"": "http://www.topografix.com/GPX/1/1"}
    assert root.findtext("trk/name", namespaces=spaces) == "Café & <back>/"
    points = root.findall("trk/trkseg/trkpt", spaces)
    assert len(points) == sum(len(leg) for leg in route["legs"]) - 1
    assert points[0].attrib == {"lat": "50.000000", "lon": "-20.000000"}
    assert points[1].findtext("ele", namespaces=spaces)


async def test_routes_are_private(client, make_client, valhalla):
    route = await add_route(client)
    other = make_client(dev_user_email="other@example.com")
    url = f"{URL}/{route['id']}"
    assert (await other.get(URL)).json() == []
    new = {"name": "Mine", "sport": "running", "waypoints": PLACES[:2]}
    for request in (other.get(url), other.get(f"{url}/gpx"), other.put(url, json=new), other.delete(url)):
        assert (await request).status_code == 404
    assert len((await client.get(URL)).json()) == 1


async def test_activity_on_a_route(client, make_client, valhalla):
    route = await add_route(client)
    activity = await add(client, sport="running", route_id=route["id"])
    url = f"{ACTIVITIES}/{activity['id']}"
    assert activity["thumbnail"] == route["thumbnail"]
    recording = (await client.get(f"{url}/recording")).json()
    assert (recording["time"], recording["latitude"], recording["longitude"]) == ([], [50, 50.02], [-20, -20])
    assert len((await client.get(f"{ACTIVITIES}/paths")).json()) == 1

    # Changing the route, or removing it, doesn't change what was done.
    changes = {"name": "Short", "sport": "running", "waypoints": PLACES[:2]}
    await client.put(f"{URL}/{route['id']}", json=changes)
    await client.patch(url, json={"name": "Same", "route_id": route["id"]})
    assert (await client.get(f"{url}/recording")).json() == recording
    await client.delete(f"{URL}/{route['id']}")
    activity = (await client.get(url)).json()
    assert activity["route_id"] is None
    assert activity["thumbnail"] == route["thumbnail"]
    await client.patch(url, json={"name": "Still the same", "route_id": None})
    assert (await client.get(f"{url}/recording")).json() == recording

    other = await add_route(client, waypoints=PLACES[:2])
    await client.patch(url, json={"route_id": other["id"]})
    assert (await client.get(f"{url}/recording")).json()["latitude"] == [50, 50.01]
    await client.patch(url, json={"route_id": None})
    assert (await client.get(f"{url}/recording")).json()["latitude"] is None
    assert (await client.get(url)).json()["thumbnail"] is None


async def test_activity_on_a_route_that_cannot_be_used(client, make_client, valhalla):
    route = await add_route(client)
    other = make_client(dev_user_email="other@example.com")
    assert (await other.post(ACTIVITIES, json={**MANUAL, "route_id": route["id"]})).status_code == 404
    assert (await other.get(ACTIVITIES)).json()["activities"] == []
    mine = await add(other)
    assert (await other.patch(f"{ACTIVITIES}/{mine['id']}", json={"route_id": route["id"]})).status_code == 404
    # Where a recorded activity went comes from its file.
    recorded = (await upload(client)).json()
    changes = {"route_id": route["id"]}
    assert (await client.patch(f"{ACTIVITIES}/{recorded['id']}", json=changes)).status_code == 422
