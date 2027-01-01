import io
import zipfile

import pytest

from app.imports.file import find_kind, parse_file
from app.imports.parsed import ImportFailed
from tests.test_rides import URL, add, upload

GPX_START = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1" xmlns:x="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">
<trk><name>Ride</name><type>{sport}</type><trkseg>"""
# Going north at about 5 metres a second.
STEP = 5 / 111_195


def make_gpx(seconds=range(0, 121), sport="cycling", climb=0.1, time=True, encoding="utf-8"):
    points = []
    for second in seconds:
        # Stands still from 60 to 80.
        moved = min(second, 60) + max(0, second - 80)
        clock = f"<time>2026-06-10T07:{30 + second // 60}:{second % 60:02}Z</time>" if time else ""
        points.append(
            f'<trkpt lat="{50 + moved * STEP:.7f}" lon="-20"><ele>{moved * climb}</ele>{clock}<extensions>'
            f"<power>200</power><x:TrackPointExtension><x:hr>{100 + second % 2 * 10}</x:hr><x:cad>80</x:cad>"
            "</x:TrackPointExtension></extensions></trkpt>"
        )
    return (GPX_START.format(sport=sport) + "".join(points) + "</trkseg></trk></gpx>").encode(encoding)


def make_tcx(sport="Biking", position=True):
    points = "".join(
        f"<Trackpoint><Time>2026-06-10T07:30:{second:02}.000Z</Time>"
        + (
            f"<Position><LatitudeDegrees>{50 + second * STEP}</LatitudeDegrees>"
            "<LongitudeDegrees>-20</LongitudeDegrees></Position>"
            if position
            else ""
        )
        + f"<DistanceMeters>{second * 6}</DistanceMeters><HeartRateBpm><Value>120</Value></HeartRateBpm>"
        "<Extensions><TPX><Speed>6.0</Speed><Watts>150</Watts></TPX></Extensions></Trackpoint>"
        for second in range(0, 60, 2)
    )
    return (
        '<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2"><Activities>'
        f'<Activity Sport="{sport}"><Id>2026-06-10T07:30:00Z</Id><Lap StartTime="2026-06-10T07:30:00Z">'
        "<TotalTimeSeconds>50</TotalTimeSeconds><DistanceMeters>348</DistanceMeters><Calories>20</Calories>"
        f"<Track>{points}</Track></Lap></Activity></Activities></TrainingCenterDatabase>"
    ).encode()


def test_gpx():
    ride = parse_file(make_gpx())
    assert ride.started_at.isoformat() == "2026-06-10T07:30:00+00:00"
    assert (ride.duration, ride.indoor, ride.local_start) == (120, False, None)
    assert ride.distance == pytest.approx(500, abs=2)
    # Speeds are worked out over a few seconds, so the edges of the stop aren't exact.
    assert ride.moving_time == pytest.approx(100, abs=7)
    assert ride.max_speed == pytest.approx(5, abs=0.1)
    assert ride.ascent == pytest.approx(10, abs=3)
    assert (ride.average_heart_rate, ride.max_heart_rate) == (105, 110)
    assert (ride.average_cadence, ride.average_power) == (80, 200)
    assert ride.streams.speed[70] == pytest.approx(0, abs=0.01)
    assert len(ride.route) == 80
    assert ride.path


def test_tcx():
    ride = parse_file(make_tcx())
    assert (ride.duration, ride.moving_time, ride.distance, ride.calories) == (58, 50, 348, 20)
    assert (ride.max_speed, ride.average_heart_rate, ride.average_power, ride.indoor) == (6, 120, 150, False)
    assert ride.ascent is None
    indoor = parse_file(make_tcx(position=False))
    assert (indoor.indoor, indoor.route, indoor.streams.latitude, indoor.distance) == (True, None, None, 348)


def test_points_far_apart():
    ride = parse_file(make_gpx(range(0, 121, 30)))
    assert ride.streams.speed is None
    assert ride.moving_time == 120


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-8"])
def test_kinds(encoding):
    assert find_kind(make_gpx(encoding=encoding)) == "gpx"
    assert parse_file(make_gpx(encoding=encoding)).duration == 120


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (make_gpx(sport="running"), "isn't a bike ride"),
        (make_tcx(sport="Running"), "isn't a bike ride"),
        (make_gpx(time=False), "planned route"),
        (make_gpx(range(1)), "no ride"),
        (make_gpx()[:-20], "couldn't be read"),
        (b"<html></html>", "couldn't be read"),
        (b'<!DOCTYPE gpx [<!ENTITY a "aaaa">]>' + b"<gpx>&a;</gpx>", "couldn't be read"),
        (make_gpx().replace(b'lat="50.0000000"', b'lat="north"'), "couldn't be read"),
        (make_gpx().replace(b"07:30:05Z", b"yesterday"), "couldn't be read"),
    ],
)
def test_bad_files(data, message):
    with pytest.raises(ImportFailed, match=message):
        parse_file(data)


async def test_upload_and_download(client):
    await client.patch("/api/v1/me", json={"timezone": "Europe/London"})
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("ride.gpx", make_gpx())
    ride = (await upload(client, packed.getvalue())).json()
    assert ride["local_start"] == "2026-06-10T08:30:00"
    file = await client.get(f"{URL}/{ride['id']}/file")
    assert file.content == make_gpx()
    assert file.headers["content-disposition"].endswith('.gpx"')
    assert "already have" in (await upload(client, make_gpx())).json()["detail"]


async def test_the_same_ride_as_another_kind_of_file(client):
    # The FIT file is from the same time.
    fit = (await upload(client)).json()
    response = await upload(client, make_tcx())
    assert (response.status_code, fit["name"] in response.json()["detail"]) == (422, True)
    await client.delete(f"{URL}/{fit['id']}")
    await add(client, local_start="2026-06-10T09:30:00")
    assert (await upload(client, make_tcx())).status_code == 201
