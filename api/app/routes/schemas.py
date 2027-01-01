import uuid
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from app.places.schemas import Latitude, Longitude
from app.sports import SportName
from app.text import storable

MOST_WAYPOINTS = 100


class Waypoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: Latitude
    longitude: Longitude
    # Such as an address. Empty for a place that was chosen on the map.
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300), AfterValidator(storable)] = ""


class RouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sport: SportName
    waypoints: Annotated[list[Waypoint], Field(min_length=2, max_length=MOST_WAYPOINTS)]


class NewRoute(RouteRequest):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(storable)
    ]


class Plan(BaseModel):
    """The way from each waypoint to the next. Distances are in metres."""

    # Each is a list of [latitude, longitude, elevation] points. The elevation can be empty.
    legs: list[list[list[float | None]]]
    distance: float
    ascent: float | None
    descent: float | None


class RouteSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sport: SportName
    name: str
    distance: float
    ascent: float | None
    descent: float | None
    thumbnail: list[list[float]] | None
    updated_at: AwareDatetime


class RouteDetails(RouteSummary):
    waypoints: list[Waypoint]
    legs: list[list[list[float | None]]]
