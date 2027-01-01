"""Reads FIT files, which Garmin and most other bike computers make."""

import io
import zipfile
import zlib
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Any

import fitdecode
from fitdecode import FitDataMessage

from app.imports.parsed import ImportFailed, ParsedRide, Streams
from app.imports.path import encode, simplify

MAX_FILE_SIZE = 25 * 1024 * 1024
# About 3 days, at one a second.
MAX_RECORDS = 250_000
ROUTE_POINTS = 80
DEGREES = 180 / 2**31
INDOOR = {"indoor_cycling", "spin", "virtual_activity"}
# Garmin's enhanced fields hold the same thing with more detail.
STREAM_FIELDS = {
    "distance": ("distance",),
    "speed": ("enhanced_speed", "speed"),
    "elevation": ("enhanced_altitude", "altitude"),
    "heart_rate": ("heart_rate",),
    "cadence": ("cadence",),
    "power": ("power",),
}
RECORD_FIELDS = {"timestamp", "position_lat", "position_long"}.union(*STREAM_FIELDS.values())

# The fields of a message that have a value, by name.
type Message = dict[str, Any]

UNREADABLE = "That file couldn't be read. It may be damaged, or not a FIT file."


def unzip(data: bytes) -> bytes:
    """The FIT file inside a ZIP, which is how Garmin Connect gives them out. Any other data comes back unchanged."""
    if not data.startswith(b"PK"):
        return data
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".fit")]
            if not names:
                raise ImportFailed("There is no FIT file in that ZIP file.")
            with archive.open(names[0]) as file:
                # Limits what is read, because a ZIP file can lie about the size of what's in it.
                content = file.read(MAX_FILE_SIZE + 1)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError, zlib.error) as error:
        raise ImportFailed(UNREADABLE) from error
    if len(content) > MAX_FILE_SIZE:
        raise ImportFailed("That file is too big.")
    return content


def parse_fit(data: bytes) -> ParsedRide:
    """Takes a few seconds for a long ride, so the server runs it in another process."""
    messages: dict[str, list[Message]] = {"file_id": [], "activity": [], "session": [], "record": []}
    try:
        with fitdecode.FitReader(io.BytesIO(data), check_crc=fitdecode.CrcCheck.RAISE) as reader:
            for frame in reader:
                if isinstance(frame, FitDataMessage) and frame.name in messages:
                    messages[frame.name].append(read_message(frame))
                    if len(messages["record"]) > MAX_RECORDS:
                        raise ImportFailed("That ride is too long.")
        return build_ride(data, messages)
    except ImportFailed:
        raise
    # A damaged file can fail in many ways, and none of them should stop a sync.
    except Exception as error:
        raise ImportFailed(UNREADABLE) from error


def read_message(frame: FitDataMessage) -> Message:
    """Only the values that are needed, because a long ride has a great many messages."""
    values = {}
    for field in frame.fields:
        if field.value is not None and (frame.name != "record" or field.name in RECORD_FIELDS):
            values.setdefault(field.name, field.value)
    return values


def value(message: Message | None, *names: str):
    """The first of these fields that has a value."""
    for name in names:
        if message and name in message:
            return message[name]
    return None


def build_ride(data: bytes, messages: dict[str, list[Message]]) -> ParsedRide:
    session = find_session(messages["session"])
    records = find_records(messages["record"], session)
    started_at = value(session, "start_time") or (value(records[0], "timestamp") if records else None)
    if started_at is None:
        raise ImportFailed("There is no ride in that file.")
    streams = build_streams(records, started_at) if records else Streams()

    # A file from a device that lost power can have no totals, so they come from what was recorded.
    duration = value(session, "total_elapsed_time") or (streams.time[-1] if streams.time else 0)
    if duration <= 0:
        raise ImportFailed("There is no ride in that file.")
    moving_time = min(value(session, "total_moving_time", "total_timer_time") or duration, duration)
    distances, speeds, heart_rates = (
        [item for item in stream or [] if item is not None]
        for stream in (streams.distance, streams.speed, streams.heart_rate)
    )
    # A device that can't measure the distance, such as for an indoor ride, can say that it's 0.
    distance = value(session, "total_distance") or (distances[-1] if distances else None) or None
    average_heart_rate = value(session, "avg_heart_rate")
    if average_heart_rate is None and heart_rates:
        average_heart_rate = round(sum(heart_rates) / len(heart_rates))

    points = find_points(streams)

    return ParsedRide(
        started_at=started_at,
        local_start=find_local_start(messages["activity"], started_at),
        duration=round(duration),
        moving_time=round(moving_time),
        indoor=value(session, "sub_sport") in INDOOR,
        file_id=find_file_id(data, messages["file_id"]),
        distance=distance,
        ascent=value(session, "total_ascent"),
        average_speed=distance / moving_time if distance else None,
        max_speed=value(session, "enhanced_max_speed", "max_speed") or max(speeds, default=None),
        average_heart_rate=average_heart_rate,
        max_heart_rate=value(session, "max_heart_rate") or max(heart_rates, default=None),
        average_cadence=value(session, "avg_cadence"),
        average_power=value(session, "avg_power"),
        calories=value(session, "total_calories"),
        route=build_route(points),
        path=encode(simplify(points)) if len(points) > 1 else None,
        streams=streams if records else None,
    )


def find_session(sessions: list[Message]) -> Message | None:
    """The longest cycling part. Almost every file has just one part, but a triathlon has several."""
    if not sessions:
        return None
    rides = [session for session in sessions if value(session, "sport") in ("cycling", "e_biking")]
    if not rides:
        raise ImportFailed("That file isn't a bike ride.")
    return max(rides, key=lambda session: value(session, "total_elapsed_time") or 0)


def find_records(records: list[Message], session: Message | None) -> list[Message]:
    """One for each second, in order, from this part of the file."""
    start, elapsed = value(session, "start_time"), value(session, "total_elapsed_time")
    end = start + timedelta(seconds=elapsed + 1) if start and elapsed else None
    by_time = {}
    for record in records:
        time = value(record, "timestamp")
        if time and (start is None or time >= start) and (end is None or time <= end):
            by_time[time] = record
    return [by_time[time] for time in sorted(by_time)]


def build_streams(records: list[Message], started_at: datetime) -> Streams:
    streams = Streams(time=[int((value(record, "timestamp") - started_at).total_seconds()) for record in records])
    for name, fields in STREAM_FIELDS.items():
        values = [value(record, *fields) for record in records]
        if any(item is not None for item in values):
            setattr(streams, name, values)

    points = [(value(record, "position_lat"), value(record, "position_long")) for record in records]
    points = [(None, None) if None in point else point for point in points]
    if any(latitude is not None for latitude, _ in points):
        streams.latitude = [to_degrees(latitude) for latitude, _ in points]
        streams.longitude = [to_degrees(longitude) for _, longitude in points]
    return streams


def to_degrees(semicircles: int | None) -> float | None:
    # 6 places is about 10 cm.
    return None if semicircles is None else round(semicircles * DEGREES, 6)


def find_points(streams: Streams) -> list[list[float]]:
    return [
        [latitude, longitude]
        for latitude, longitude in zip(streams.latitude or [], streams.longitude or [], strict=True)
        if latitude is not None
    ]


def build_route(points: list[list[float]]) -> list[list[float]] | None:
    if len(points) < 2:
        return None
    if len(points) <= ROUTE_POINTS:
        return points
    step = (len(points) - 1) / (ROUTE_POINTS - 1)
    return [points[round(index * step)] for index in range(ROUTE_POINTS)]


def find_local_start(activities: list[Message], started_at: datetime) -> datetime | None:
    """The file says what the clock showed at the end of the ride, as well as the real time."""
    activity = activities[0] if activities else None
    local, real = value(activity, "local_timestamp"), value(activity, "timestamp")
    if not isinstance(local, datetime) or not isinstance(real, datetime):
        return None
    offset = local.replace(tzinfo=None) - real.replace(tzinfo=None)
    # Every timezone is a multiple of 15 minutes, but the two clocks can be slightly apart.
    offset = round(offset / timedelta(minutes=15)) * timedelta(minutes=15)
    # A bike computer that hasn't set its clock can be years out.
    if abs(offset) > timedelta(hours=14):
        return None
    return (started_at + offset).replace(tzinfo=None)


def find_file_id(data: bytes, file_ids: list[Message]) -> str:
    """The same for every copy of a recording, even if Garmin Connect has changed something else in the file."""
    file_id = file_ids[0] if file_ids else None
    serial, created = value(file_id, "serial_number"), value(file_id, "time_created")
    if serial and isinstance(created, datetime):
        return f"{serial}-{int(created.timestamp())}"
    return sha256(data).hexdigest()
