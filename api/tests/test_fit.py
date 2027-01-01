import io
import zipfile
from datetime import UTC, datetime

import pytest

from app import path
from app.imports import file
from app.imports.file import unzip
from app.imports.fit import parse_fit
from app.imports.parsed import ImportFailed
from tests.fit_files import INDOOR_CYCLING, RUNNING, SWIMMING, TREADMILL, make_fit


def zipped(name: str, content: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, content)
    return buffer.getvalue()


def test_outdoor_activity():
    activity = parse_fit(make_fit())
    assert activity.started_at == datetime(2026, 6, 10, 7, 30, tzinfo=UTC)
    assert activity.local_start == datetime(2026, 6, 10, 8, 30)
    assert (activity.duration, activity.moving_time, activity.distance, activity.indoor) == (600, 600, 4800, False)
    assert activity.average_speed == pytest.approx(8)
    assert (activity.max_speed, activity.ascent, activity.calories) == (9, 40, 300)
    assert (activity.average_heart_rate, activity.max_heart_rate) == (130, 150)
    assert activity.file_id.startswith("12345-")

    streams = activity.streams
    assert streams.time == list(range(601))
    assert (streams.latitude[0], streams.longitude[0]) == (50, -19.985)
    assert (streams.elevation[0], streams.speed[0], streams.heart_rate[0]) == (50, 8, 130)
    assert streams.power is None
    assert len(activity.thumbnail) == path.THUMBNAIL_POINTS
    assert activity.thumbnail[0] == activity.thumbnail[-1] == [50, -19.985]


def test_indoor_activity_without_gps():
    activity = parse_fit(make_fit(gps=False, sub_sport=INDOOR_CYCLING))
    assert activity.indoor
    assert (activity.thumbnail, activity.streams.latitude, activity.streams.longitude) == (None, None, None)
    assert activity.distance == 4800


def test_no_heart_rate():
    activity = parse_fit(make_fit(heart_rate=False))
    assert (activity.average_heart_rate, activity.max_heart_rate, activity.streams.heart_rate) == (None, None, None)


def test_pause():
    activity = parse_fit(make_fit(pause=(4, 3)))
    assert (activity.duration, activity.moving_time) == (600, 420)
    assert 300 not in activity.streams.time


def test_file_without_totals():
    activity = parse_fit(make_fit(session=False))
    assert (activity.duration, activity.distance, activity.average_heart_rate, activity.max_heart_rate) == (
        600,
        4800,
        130,
        150,
    )


@pytest.mark.parametrize(("hours", "expected"), [(-8, 23), (5.75, 13), (0, 7), (24 * 365, None)])
def test_local_start(hours, expected):
    local_start = parse_fit(make_fit(offset_hours=hours, minutes=1)).local_start
    assert (local_start and local_start.hour) == expected


def test_copies_have_the_same_id():
    def file_id(**values):
        return parse_fit(make_fit(minutes=1, **values)).file_id

    assert file_id() == file_id(heart_rate=False)
    assert file_id() != file_id(serial=2)
    assert file_id(serial=0) != file_id(serial=0, heart_rate=False)


@pytest.mark.parametrize("data", [b"not a FIT file", make_fit()[:5000], make_fit()[:-2] + b"xx"])
def test_damaged_file(data):
    with pytest.raises(ImportFailed, match="couldn't be read"):
        parse_fit(data)


def test_another_sport():
    with pytest.raises(ImportFailed, match="isn't a ride or run"):
        parse_fit(make_fit(sport=SWIMMING))


def test_runs():
    run = parse_fit(make_fit(sport=RUNNING, sub_sport=None))
    assert (run.sport, run.indoor, run.average_cadence) == ("running", False, 85)
    assert parse_fit(make_fit(sport=RUNNING, sub_sport=TREADMILL, gps=False)).indoor


def test_sport_from_garmin_connect_wins():
    """The user can change it there, which doesn't change the file."""
    assert parse_fit(make_fit(sport=SWIMMING), "running").sport == "running"
    assert parse_fit(make_fit()).sport == "cycling"


def test_zip(monkeypatch):
    assert unzip(b"plain") == b"plain"
    assert unzip(zipped("1_ACTIVITY.fit", b"activity")) == b"activity"
    with pytest.raises(ImportFailed, match="no FIT, GPX or TCX file"):
        unzip(zipped("activity.txt", b"activity"))
    with pytest.raises(ImportFailed, match="couldn't be read"):
        unzip(b"PK damaged")
    monkeypatch.setattr(file, "MAX_FILE_SIZE", 1000)
    with pytest.raises(ImportFailed, match="too big"):
        unzip(zipped("bomb.fit", bytes(1001)))
