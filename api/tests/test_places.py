import httpx
import pytest

URL = "/api/v1/places/search"
HOME = {"name": "1 High Street, Leith", "latitude": 55.97, "longitude": -3.17}


@pytest.fixture
def photon(client):
    """Answers every search with what is in the list, and keeps what was asked."""
    answers, requests = [], []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return answers[-1]

    service = client._transport.app.state.photon
    service.transport, service.gap = httpx.MockTransport(answer), 0
    return answers, requests


def feature(**properties):
    return {"type": "Feature", "properties": properties, "geometry": {"type": "Point", "coordinates": [-3.2, 55.9]}}


async def test_search(client, photon):
    answers, requests = photon
    features = [
        feature(housenumber="10", street="High Street", district="Leith", city="Edinburgh", county="Edinburgh"),
        feature(name="Edinburgh Castle", street="Castlehill", postcode="EH1 2NG"),
        feature(),
    ]
    answers.append(httpx.Response(200, json={"features": features}))
    places = (await client.post(URL, json={"text": "high street & co"})).json()
    assert places[0] == {"name": "10 High Street, Leith, Edinburgh", "latitude": 55.9, "longitude": -3.2}
    assert [place["name"] for place in places[1:]] == ["Edinburgh Castle, Castlehill, EH1 2NG", "Unnamed place"]
    assert requests[0].url.params["q"] == "high street & co"
    # Says nothing about the user.
    assert "example.com" not in str(requests[0].headers)


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500),
        httpx.Response(429),
        httpx.Response(400),
        httpx.Response(302, headers={"Location": "http://localhost"}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"features": [{}]}),
    ],
)
async def test_search_has_problems(client, photon, answer):
    photon[0].append(answer)
    response = await client.post(URL, json={"text": "somewhere"})
    assert response.status_code == 503
    assert response.json()["detail"].startswith("The address search")


async def test_short_search(client, photon):
    assert (await client.post(URL, json={"text": "a"})).status_code == 422
    assert photon[1] == []


async def test_home(client, make_client):
    assert (await client.patch("/api/v1/me", json={"home": HOME})).json()["home"] == HOME
    assert (await client.patch("/api/v1/me", json={"units": "mi"})).json()["home"] == HOME
    assert (await make_client(dev_user_email="other@example.com").get("/api/v1/me")).json()["home"] is None
    assert (await client.patch("/api/v1/me", json={"home": None})).json()["home"] is None


@pytest.mark.parametrize("change", [{"latitude": 91}, {"longitude": None}, {"name": " "}, {"extra": 1}])
async def test_bad_home(client, change):
    assert (await client.patch("/api/v1/me", json={"home": {**HOME, **change}})).status_code == 422
