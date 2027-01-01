"""Finds the way between places with Valhalla (https://github.com/valhalla/valhalla), which also knows the elevation."""

import logging
import math
from collections import OrderedDict
from collections.abc import Sequence
from itertools import pairwise

from app.outside import Service, ServiceUnavailable
from app.path import decode, find_ascent, metres_between
from app.routes.schemas import Plan, Waypoint
from app.sports import SPORTS

logger = logging.getLogger(__name__)

# The public server's limits for one request are a bit higher than these.
MOST_PLACES = 20
LONGEST = 140_000
# In a straight line between the waypoints. Longer ones would make everything slow.
LONGEST_ROUTE = 1_000_000
# Metres between the elevations to ask for, which is about as precise as they are.
ELEVATION_INTERVAL = 30
# Longer straight lines are split, so that they have elevations along the way.
LONGEST_LINE = 50
# Lower than anywhere on land. It stands for an unknown elevation.
LOWEST = -500
# About 20 MB.
MOST_REMEMBERED_POINTS = 100_000

# Valhalla's own numbers for what's wrong with a request.
NO_ROAD = {170, 171, 442}
TOO_FAR = 154

type Leg = list[list[float | None]]
type Key = tuple[str, float, float, float, float]


class NoWay(Exception):
    """The message is shown to the user."""


class Planner:
    def __init__(self, valhalla: Service) -> None:
        self.valhalla = valhalla
        # The latest legs. A change to a route usually only changes one or two of them.
        self.remembered: OrderedDict[Key, Leg] = OrderedDict()
        self.size = 0

    async def plan(self, sport: str, waypoints: Sequence[Waypoint]) -> Plan:
        costing = SPORTS[sport].routing
        pairs = list(pairwise(waypoints))
        if sum(straight_line(*pair) for pair in pairs) > LONGEST_ROUTE:
            raise NoWay("That route is too long.")
        legs = [self.recall(key_of(costing, *pair)) for pair in pairs]
        for first, last in find_gaps(pairs, legs):
            legs[first:last] = await self.ask(costing, waypoints[first : last + 1])
            for pair, leg in zip(pairs[first:last], legs[first:last], strict=True):
                self.remember(key_of(costing, *pair), leg)
        return measure(legs)

    def recall(self, key: Key) -> Leg | None:
        if key in self.remembered:
            self.remembered.move_to_end(key)
        return self.remembered.get(key)

    def remember(self, key: Key, leg: Leg) -> None:
        self.size += len(leg) - len(self.remembered.pop(key, []))
        self.remembered[key] = leg
        while self.size > MOST_REMEMBERED_POINTS:
            self.size -= len(self.remembered.popitem(last=False)[1])

    def remember_route(self, sport: str, waypoints: Sequence[Waypoint], legs: list[Leg]) -> None:
        """For when someone opens a saved route, so that the parts they don't change stay as they were."""
        for pair, leg in zip(pairwise(waypoints), legs, strict=True):
            self.remember(key_of(SPORTS[sport].routing, *pair), leg)

    async def ask(self, costing: str, waypoints: Sequence[Waypoint]) -> list[Leg]:
        request = {
            "locations": [{"lat": place.latitude, "lon": place.longitude} for place in waypoints],
            "costing": costing,
            "elevation_interval": ELEVATION_INTERVAL,
            "directions_type": "none",
        }
        response = await self.valhalla.send("POST", "/route", json=request)
        try:
            answer = response.json()
            if response.status_code == 200:
                legs = [build_leg(leg) for leg in answer["trip"]["legs"]]
                if len(legs) == len(waypoints) - 1:
                    return legs
            problem = answer.get("error_code")
        # Not the error itself, because it can include places.
        except Exception as error:
            problem = type(error).__name__
        if problem in NO_ROAD:
            raise NoWay("There's no way to get there. Move the point nearer to a road or path.")
        if problem == TOO_FAR:
            raise NoWay("Those points are too far apart. Add one in between.")
        logger.error("The route planner gave an unexpected answer: %d, %s", response.status_code, problem)
        raise ServiceUnavailable("The route planner didn't work. Try again shortly.")


def key_of(costing: str, start: Waypoint, end: Waypoint) -> Key:
    return costing, start.latitude, start.longitude, end.latitude, end.longitude


def straight_line(start: Waypoint, end: Waypoint) -> float:
    return metres_between(start.latitude, start.longitude, end.latitude, end.longitude)


def find_gaps(pairs: list[tuple[Waypoint, Waypoint]], legs: list[Leg | None]) -> list[tuple[int, int]]:
    """Which legs to ask for together, as the first one and the one after the last."""
    gaps, first, length = [], None, 0.0
    for index, ((start, end), leg) in enumerate(zip(pairs, legs, strict=True)):
        if leg is not None:
            first = None
            continue
        straight = straight_line(start, end)
        if first is None or index - first + 2 > MOST_PLACES or length + straight > LONGEST:
            first, length = index, 0.0
            gaps.append((first, first))
        length += straight
        gaps[-1] = (first, index + 1)
    return gaps


def build_leg(answer: dict) -> Leg:
    shape = decode(answer["shape"], 6)
    points, along = [shape[0]], [0.0]
    for start, end in pairwise(shape):
        length = metres_between(*start, *end)
        parts = max(1, math.ceil(length / LONGEST_LINE))
        for part in range(1, parts + 1):
            points.append([a + (b - a) * part / parts for a, b in zip(start, end, strict=True)])
            along.append(along[-1] + length / parts)
    elevations = find_elevations(answer, along)
    return [
        [round(latitude, 6), round(longitude, 6), elevation]
        for (latitude, longitude), elevation in zip(points, elevations, strict=True)
    ]


def find_elevations(answer: dict, along: list[float]) -> list[float | None]:
    """The elevation at each of these distances from the start, which are in order."""
    heights = answer.get("elevation") or []
    interval = answer.get("elevation_interval") or ELEVATION_INTERVAL
    # Valhalla measures a little differently.
    scale = answer["summary"]["length"] * 1000 / along[-1] if along[-1] else 1
    result = []
    for distance in along:
        place = distance * scale / interval
        before = int(place)
        near = [height for height in heights[before : before + 2] if height is not None and height > LOWEST]
        if not near:
            result.append(None)
        else:
            result.append(round(near[0] + (near[-1] - near[0]) * (place - before), 1))
    return result


def measure(legs: list[Leg]) -> Plan:
    distance = sum(metres_between(*start[:2], *end[:2]) for leg in legs for start, end in pairwise(leg))
    elevation = [point[2] for leg in legs for point in leg]
    return Plan(legs=legs, distance=distance, ascent=find_ascent(elevation), descent=find_ascent(elevation[::-1]))
