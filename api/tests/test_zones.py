import pytest

from app.activities.zones import find_zones
from tests.test_activities import URL, upload


def times(*args):
    return [zone.seconds for zone in find_zones(*args)]


def test_zones_start_at_parts_of_the_highest_heart_rate():
    zones = find_zones([0, 1], [100, 100], 190)
    assert [(zone.number, zone.starts_at) for zone in zones] == [
        (0, 0),
        (1, 95),
        (2, 114),
        (3, 133),
        (4, 152),
        (5, 171),
    ]


@pytest.mark.parametrize(
    ("time", "heart_rate", "expected"),
    [
        # The last reading has nothing after it to say how long it lasted.
        ([0, 1, 5, 6], [99, 100, 180, 200], [1, 4, 0, 0, 0, 1]),
        # A pause, and a missing reading.
        ([0, 1, 300, 301, 302], [100, 100, None, 120, 120], [0, 1, 1, 0, 0, 0]),
        # Over the highest, which people often set too low.
        ([0, 1], [230, 230], [0, 0, 0, 0, 0, 1]),
    ],
)
def test_time_in_zones(time, heart_rate, expected):
    assert times(time, heart_rate, 200) == expected


def test_no_zones():
    assert find_zones([0, 1], None, 200) == find_zones([0, 1], [100, 100], None) == []


async def test_zones_of_an_activity(client):
    activity_id = (await upload(client)).json()["id"]
    url = f"{URL}/{activity_id}/recording"
    assert (await client.get(url)).json()["zones"] == []
    assert (await client.patch("/api/v1/me", json={"max_heart_rate": 180})).json()["max_heart_rate"] == 180
    assert sum(zone["seconds"] for zone in (await client.get(url)).json()["zones"]) == 60


@pytest.mark.parametrize("value", [99, 241, "fast"])
async def test_impossible_highest_heart_rate(client, value):
    assert (await client.patch("/api/v1/me", json={"max_heart_rate": value})).status_code == 422
