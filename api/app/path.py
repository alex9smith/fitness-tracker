"""Measures paths, and makes them small enough to draw every activity on one map."""

import math
from itertools import accumulate

EARTH_RADIUS = 6_371_000
METRES_PER_DEGREE = 111_320
# Narrower than most roads look, at the zooms where a whole activity fits on the screen.
TOLERANCE = 10
THUMBNAIL_POINTS = 80
# Smaller climbs than this are mostly noise.
CLIMB_STEP = 3


def build_thumbnail(points: list[list[float]]) -> list[list[float]] | None:
    """A few points, for the small picture in the timeline."""
    if len(points) < 2:
        return None
    if len(points) <= THUMBNAIL_POINTS:
        return points
    step = (len(points) - 1) / (THUMBNAIL_POINTS - 1)
    return [points[round(index * step)] for index in range(THUMBNAIL_POINTS)]


def simplify(points: list[list[float]], tolerance: float = TOLERANCE) -> list[list[float]]:
    """Leaves out points that are within some metres of the line without them (the Ramer–Douglas–Peucker method)."""
    if len(points) < 3:
        return points
    across = METRES_PER_DEGREE * math.cos(math.radians(points[0][0]))
    flat = [(longitude * across, latitude * METRES_PER_DEGREE) for latitude, longitude in points]
    kept = {0, len(points) - 1}
    parts = [(0, len(points) - 1)]
    while parts:
        first, last = parts.pop()
        if last - first < 2:
            continue
        (x, y), (end_x, end_y) = flat[first], flat[last]
        dx, dy = end_x - x, end_y - y
        length = dx * dx + dy * dy
        furthest, index = -1.0, first
        for current in range(first + 1, last):
            px, py = flat[current][0] - x, flat[current][1] - y
            # The nearest place on the line, which is one of its ends if the point is past them.
            along = min(1.0, max(0.0, (px * dx + py * dy) / length)) if length else 0.0
            distance = (px - along * dx) ** 2 + (py - along * dy) ** 2
            if distance > furthest:
                furthest, index = distance, current
        if furthest > tolerance * tolerance:
            kept.add(index)
            parts += [(first, index), (index, last)]
    return [points[index] for index in sorted(kept)]


def encode(points: list[list[float]]) -> str:
    """Google's polyline format, with 5 decimal places. It takes about a quarter of the space of a list of numbers."""
    result = []
    previous = (0, 0)
    for point in points:
        current = tuple(round(value * 100_000) for value in point)
        for now, before in zip(current, previous, strict=True):
            step = now - before
            bits = ~(step << 1) if step < 0 else step << 1
            while bits >= 0x20:
                result.append(chr((0x20 | (bits & 0x1F)) + 63))
                bits >>= 5
            result.append(chr(bits + 63))
        previous = current
    return "".join(result)


def decode(text: str, places: int = 5) -> list[list[float]]:
    """The opposite of encode."""
    values, bits, shift = [], 0, 0
    for character in text:
        part = ord(character) - 63
        bits |= (part & 0x1F) << shift
        shift += 5
        if part < 0x20:
            values.append(~(bits >> 1) if bits & 1 else bits >> 1)
            bits = shift = 0
    size = 10**places
    return [
        [latitude / size, longitude / size]
        for latitude, longitude in zip(accumulate(values[::2]), accumulate(values[1::2]), strict=True)
    ]


def metres_between(latitude: float, longitude: float, other_latitude: float, other_longitude: float) -> float:
    """The haversine formula."""
    first, second = math.radians(latitude), math.radians(other_latitude)
    across = math.radians(other_longitude - longitude)
    part = math.sin((second - first) / 2) ** 2 + math.cos(first) * math.cos(second) * math.sin(across / 2) ** 2
    return 2 * EARTH_RADIUS * math.asin(min(1, math.sqrt(part)))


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
