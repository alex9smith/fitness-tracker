import time

import pytest

from app.path import decode, encode, simplify
from tests.fit_files import make_fit
from tests.test_activities import URL, add, upload


def test_encode():
    # The example in Google's description of the format.
    assert encode([[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]) == "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
    assert decode("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        ([[50, 0], [50.01, 0]], [0, 1]),
        # About 1 metre off the line, and then about 100.
        ([[50, 0], [50.01, 0.000014], [50.02, 0]], [0, 2]),
        ([[50, 0], [50.01, 0.0014], [50.02, 0]], [0, 1, 2]),
        # Out and back to the same place.
        ([[50, 0], [50.01, 0], [50, 0]], [0, 1, 2]),
        ([[50, 0]] * 5, [0, 4]),
    ],
)
def test_simplify(points, expected):
    assert simplify(points) == [points[index] for index in expected]


def test_a_long_activity_is_quick_and_small():
    points = [[50 + (i % 500) / 5000, i / 20000] for i in range(20_000)]
    start = time.perf_counter()
    assert len(simplify(points)) < 200
    assert time.perf_counter() - start < 5


async def test_paths(client, make_client):
    await upload(client)
    await upload(client, make_fit(minutes=1, serial=2, gps=False))
    await add(client)
    (activity,) = (await client.get(f"{URL}/paths")).json()
    assert activity["local_start"] == "2026-06-10T08:30:00"
    assert 10 < len(activity["path"]) < 1000
    assert "path" not in (await client.get(URL)).json()["activities"][0]
    assert (await make_client(dev_user_email="other@example.com").get(f"{URL}/paths")).json() == []
