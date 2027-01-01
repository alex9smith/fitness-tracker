"""Reads GPX and TCX files, which most apps and websites can export."""

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from itertools import pairwise
from xml.etree.ElementTree import Element, ParseError, fromstring

from app.imports.parsed import MAX_RECORDS, OTHER_SPORT, UNREADABLE, ImportFailed, ParsedActivity, Streams
from app.imports.path import build_thumbnail, encode, simplify
from app.sports import SPORTS

EARTH_RADIUS = 6_371_000
# Slower than walking, so it's standing still and the position is only wandering.
STILL = 0.5
# A longer gap between two points is a pause.
LONGEST_GAP = 60
# Seconds either side of a point to work its speed out from, because positions are only good to a few metres.
SPEED_WINDOW = 3
# Smaller climbs than this are mostly noise.
CLIMB_STEP = 3


@dataclass
class Point:
    time: datetime
    latitude: float | None = None
    longitude: float | None = None
    elevation: float | None = None
    distance: float | None = None
    speed: float | None = None
    heart_rate: int | None = None
    cadence: int | None = None
    power: int | None = None


@dataclass
class Recording:
    points: list[Point]
    # Empty if the file doesn't say, or says something vague.
    sport: str | None
    # What the file itself says, which is better than working it out.
    totals: dict[str, float] = field(default_factory=dict)


def parse_xml(data: bytes, sport: str | None = None) -> ParsedActivity:
    # Neither kind of file has one. They can make a small file use a lot of memory.
    if b"<!DOCTYPE" in data:
        raise ImportFailed(UNREADABLE)
    try:
        root = fromstring(data)
        readers = {"gpx": read_gpx, "TrainingCenterDatabase": read_tcx}
        if name_of(root) not in readers:
            raise ImportFailed(UNREADABLE)
        return build_activity(data, readers[name_of(root)](root, sport))
    except (ParseError, ValueError, OverflowError, LookupError) as error:
        raise ImportFailed(UNREADABLE) from error


def name_of(element: Element) -> str:
    """Without the namespace, because apps use different ones for the same thing."""
    return element.tag.rpartition("}")[2]


def find_all(element: Element, name: str) -> list[Element]:
    return [child for child in element.iter() if name_of(child) == name]


def read_values(element: Element) -> dict[str, str]:
    """The text of everything inside, by name."""
    return {name_of(child): child.text.strip() for child in element.iter() if child.text and child.text.strip()}


def to_number(text: str | None) -> float | None:
    if text is None:
        return None
    number = float(text)
    return number if math.isfinite(number) else None


def to_whole(text: str | None, most: int = 10_000) -> int | None:
    number = to_number(text)
    # Sensors can send nonsense when they lose contact.
    return round(number) if number is not None and 0 <= number <= most else None


def to_time(text: str) -> datetime:
    time = datetime.fromisoformat(text)
    return time.astimezone(UTC) if time.tzinfo else time.replace(tzinfo=UTC)


def to_position(latitude: str | None, longitude: str | None) -> tuple[float | None, float | None]:
    position = to_number(latitude), to_number(longitude)
    if None in position or abs(position[0]) > 90 or abs(position[1]) > 180:
        return None, None
    return round(position[0], 6), round(position[1], 6)


def find_sport(text: str | None) -> str | None:
    """Files often don't say, or say something vague, so this only refuses what the app clearly doesn't know."""
    text = (text or "").lower()
    for name, sport in SPORTS.items():
        if any(word in text for word in sport.words):
            return name
    if any(word in text for word in ("walk", "hik", "swim", "row", "ski")):
        raise ImportFailed(OTHER_SPORT)
    return None


def read_gpx(root: Element, sport: str | None) -> Recording:
    for track in find_all(root, "trk"):
        sport = sport or find_sport(next((child.text for child in track if name_of(child) == "type"), None))
    points = []
    for element in find_all(root, "trkpt"):
        values = read_values(element)
        if "time" not in values:
            continue
        latitude, longitude = to_position(element.get("lat"), element.get("lon"))
        points.append(
            Point(
                time=to_time(values["time"]),
                latitude=latitude,
                longitude=longitude,
                elevation=to_number(values.get("ele")),
                heart_rate=to_whole(values.get("hr")) or None,
                cadence=to_whole(values.get("cad")),
                power=to_whole(values.get("power")),
            )
        )
    if not points:
        raise ImportFailed("There is no activity in that file. It may be a planned route, which has no times.")
    return Recording(points, sport)


def read_tcx(root: Element, sport: str | None) -> Recording:
    activities = find_all(root, "Activity")
    if not activities:
        raise ImportFailed("There is no activity in that file.")
    activity = activities[0]
    sport = sport or find_sport(activity.get("Sport"))

    points = []
    for element in find_all(activity, "Trackpoint"):
        values = read_values(element)
        latitude, longitude = to_position(values.get("LatitudeDegrees"), values.get("LongitudeDegrees"))
        points.append(
            Point(
                time=to_time(values["Time"]),
                latitude=latitude,
                longitude=longitude,
                elevation=to_number(values.get("AltitudeMeters")),
                distance=to_number(values.get("DistanceMeters")),
                speed=to_number(values.get("Speed")),
                # The number is inside another element.
                heart_rate=to_whole(values.get("Value")) or None,
                cadence=to_whole(values.get("Cadence") or values.get("RunCadence")),
                power=to_whole(values.get("Watts")),
            )
        )
    totals = {"moving_time": 0.0, "distance": 0.0, "calories": 0.0}
    for lap in find_all(activity, "Lap"):
        # Only the lap's own values, and not those of the points inside it.
        values = {name_of(child): child.text for child in lap}
        totals["moving_time"] += to_number(values.get("TotalTimeSeconds")) or 0
        totals["distance"] += to_number(values.get("DistanceMeters")) or 0
        totals["calories"] += to_number(values.get("Calories")) or 0
    return Recording(points, sport, totals)


def build_activity(data: bytes, recording: Recording) -> ParsedActivity:
    by_time = {point.time.replace(microsecond=0): point for point in recording.points}
    times = sorted(by_time)
    points = [by_time[time] for time in times]
    if len(points) < 2:
        raise ImportFailed("There is no activity in that file.")
    if len(points) > MAX_RECORDS:
        raise ImportFailed("That activity is too long.")

    seconds = [int((time - times[0]).total_seconds()) for time in times]
    distances = find_distances(points)
    speeds = find_speeds(points, seconds, distances)
    streams = Streams(time=seconds, distance=distances, speed=speeds)
    for name in ("latitude", "longitude", "elevation", "heart_rate", "cadence", "power"):
        values = [getattr(point, name) for point in points]
        if any(value is not None for value in values):
            setattr(streams, name, values)

    duration = seconds[-1]
    moving_time = recording.totals.get("moving_time") or find_moving_time(seconds, speeds)
    moving_time = max(1, round(min(moving_time or duration, duration)))
    distance = recording.totals.get("distance") or (distances[-1] if distances else None) or None
    heart_rates, cadences, powers = (
        [value for value in stream or [] if value is not None]
        for stream in (streams.heart_rate, streams.cadence, streams.power)
    )
    positions = [[point.latitude, point.longitude] for point in points if point.latitude is not None]
    return ParsedActivity(
        started_at=times[0],
        # These files only have the real time, and not what the clock showed.
        local_start=None,
        duration=duration,
        moving_time=moving_time,
        sport=recording.sport,
        # Apps for indoor bikes and treadmills leave the position out.
        indoor=not positions,
        file_id=sha256(data).hexdigest(),
        distance=distance,
        ascent=find_ascent(streams.elevation),
        average_speed=distance / moving_time if distance else None,
        max_speed=max((speed for speed in speeds or [] if speed is not None), default=None),
        average_heart_rate=average(heart_rates),
        max_heart_rate=max(heart_rates, default=None),
        average_cadence=average([cadence for cadence in cadences if cadence]),
        average_power=average(powers),
        calories=round(recording.totals.get("calories", 0)) or None,
        thumbnail=build_thumbnail(positions),
        path=encode(simplify(positions)) if len(positions) > 1 else None,
        streams=streams,
    )


def average(values: list[int]) -> int | None:
    return round(sum(values) / len(values)) if values else None


def find_distances(points: list[Point]) -> list[float | None] | None:
    """From the start to each point."""
    if any(point.distance is not None for point in points):
        return [point.distance for point in points]
    if all(point.latitude is None for point in points):
        return None
    result, total, last = [], 0.0, None
    for point in points:
        if point.latitude is not None:
            if last:
                total += metres_between(last, point)
            last = point
        result.append(total)
    return result


def metres_between(start: Point, end: Point) -> float:
    """The haversine formula."""
    first, second = math.radians(start.latitude), math.radians(end.latitude)
    across = math.radians(end.longitude - start.longitude)
    part = math.sin((second - first) / 2) ** 2 + math.cos(first) * math.cos(second) * math.sin(across / 2) ** 2
    return 2 * EARTH_RADIUS * math.asin(min(1, math.sqrt(part)))


def find_speeds(
    points: list[Point], seconds: list[int], distances: list[float | None] | None
) -> list[float | None] | None:
    if any(point.speed is not None for point in points):
        return [point.speed for point in points]
    if distances is None or None in distances:
        return None
    speeds, first, last = [], 0, 0
    for now in seconds:
        while seconds[first] < now - SPEED_WINDOW:
            first += 1
        while last + 1 < len(seconds) and seconds[last + 1] <= now + SPEED_WINDOW:
            last += 1
        time = seconds[last] - seconds[first]
        speeds.append((distances[last] - distances[first]) / time if time else None)
    # A file with few points has none that are close enough together.
    return speeds if any(speed is not None for speed in speeds) else None


def find_moving_time(seconds: list[int], speeds: list[float | None] | None) -> int | None:
    if speeds is None:
        return None
    return sum(
        end - start
        for (start, end), speed in zip(pairwise(seconds), speeds[1:], strict=True)
        if end - start <= LONGEST_GAP and speed is not None and speed > STILL
    )


def find_ascent(elevation: list[float | None] | None) -> float | None:
    """Only counts a climb once it's high enough to be real."""
    heights = [height for height in elevation or [] if height is not None]
    if not heights:
        return None
    total, low = 0.0, heights[0]
    for height in heights:
        if height >= low + CLIMB_STEP:
            total += height - low
            low = height
        elif height < low:
            low = height
    return round(total, 1)
