import io
import zipfile

import pytest

from app.imports.file import find_kind, parse_file
from app.imports.parsed import ImportFailed
from app.imports.xml import parse_xml
from tests.test_activities import URL, add, upload

GPX_START = """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1" xmlns:x="http://www.garmin.com/xmlschemas/TrackPointExtension/v1">
<trk><name>Activity</name><type>{sport}</type><trkseg>"""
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
    activity = parse_file(make_gpx())
    assert activity.started_at.isoformat() == "2026-06-10T07:30:00+00:00"
    assert (activity.duration, activity.indoor, activity.local_start) == (120, False, None)
    assert activity.distance == pytest.approx(500, abs=2)
    # Speeds are worked out over a few seconds, so the edges of the stop aren't exact.
    assert activity.moving_time == pytest.approx(100, abs=7)
    assert activity.max_speed == pytest.approx(5, abs=0.1)
    assert activity.ascent == pytest.approx(10, abs=3)
    assert (activity.average_heart_rate, activity.max_heart_rate) == (105, 110)
    assert (activity.average_cadence, activity.average_power) == (80, 200)
    assert activity.streams.speed[70] == pytest.approx(0, abs=0.01)
    assert len(activity.thumbnail) == 80
    assert activity.path


def test_tcx():
    activity = parse_file(make_tcx())
    assert (activity.duration, activity.moving_time, activity.distance, activity.calories) == (58, 50, 348, 20)
    assert (activity.max_speed, activity.average_heart_rate, activity.average_power, activity.indoor) == (
        6,
        120,
        150,
        False,
    )
    assert activity.ascent is None
    indoor = parse_file(make_tcx(position=False))
    assert (indoor.indoor, indoor.thumbnail, indoor.streams.latitude, indoor.distance) == (True, None, None, 348)


@pytest.mark.parametrize(
    ("sport", "expected"), [("trail_running", "running"), ("Ride", "cycling"), ("Other", None), ("9", None)]
)
def test_sports(sport, expected):
    assert parse_file(make_gpx(sport=sport)).sport == parse_file(make_tcx(sport=sport)).sport == expected


async def test_sport_for_files_that_dont_say(client):
    files = {"file": ("a.gpx", make_gpx(sport=""))}
    run = await client.post(f"{URL}/upload", files=files, data={"sport": "running"})
    assert run.json()["sport"] == "running"


def test_points_far_apart():
    activity = parse_file(make_gpx(range(0, 121, 30)))
    assert activity.streams.speed is None
    assert activity.moving_time == 120


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-8"])
def test_kinds(encoding):
    assert find_kind(make_gpx(encoding=encoding)) == "gpx"
    assert parse_file(make_gpx(encoding=encoding)).duration == 120


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (make_gpx(sport="hiking"), "isn't a ride or run"),
        (make_tcx(sport="Swimming"), "isn't a ride or run"),
        (make_gpx(time=False), "planned route"),
        (make_gpx(range(1)), "no activity"),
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


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-16-le", "utf-16-be"])
def test_doctype_is_refused(encoding):
    text = make_gpx().decode()
    start = text.index("<gpx")
    for doctype, is_refused in (("", False), ('<!DOCTYPE gpx [<!ENTITY a "aaaa">]>', True)):
        data = (doctype + text[start:]).encode(encoding)
        if is_refused:
            with pytest.raises(ImportFailed):
                parse_xml(data)
        else:
            assert parse_xml(data).duration == 120


async def test_upload_and_download(client):
    await client.patch("/api/v1/me", json={"timezone": "Europe/London"})
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr("activity.gpx", make_gpx())
    activity = (await upload(client, packed.getvalue())).json()
    assert activity["local_start"] == "2026-06-10T08:30:00"
    file = await client.get(f"{URL}/{activity['id']}/file")
    assert file.content == make_gpx()
    assert file.headers["content-disposition"].endswith('.gpx"')
    assert "already have" in (await upload(client, make_gpx())).json()["detail"]


async def test_the_same_activity_as_another_kind_of_file(client):
    # The FIT file is from the same time.
    fit = (await upload(client)).json()
    response = await upload(client, make_tcx())
    assert (response.status_code, fit["name"] in response.json()["detail"]) == (422, True)
    await client.delete(f"{URL}/{fit['id']}")
    await add(client, local_start="2026-06-10T09:30:00")
    assert (await upload(client, make_tcx())).status_code == 201
