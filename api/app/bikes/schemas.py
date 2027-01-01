import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.activities.schemas import Name

Before = Annotated[float, Field(ge=0, le=1_000_000_000, allow_inf_nan=False)]
Every = Annotated[float, Field(ge=1000, le=1_000_000_000, allow_inf_nan=False)]
Since = Annotated[date, Field(ge=date(1900, 1, 1), le=date(2200, 1, 1))]


class PartResponse(BaseModel):
    """Distances are in metres."""

    id: uuid.UUID
    name: str
    since: date
    every: float | None
    distance: float


class BikeResponse(BaseModel):
    """Distances are in metres."""

    id: uuid.UUID
    name: str
    is_default: bool
    distance_before: float
    # Including the distance before.
    distance: float
    rides: int
    parts: list[PartResponse]


class Bikes(BaseModel):
    bikes: list[BikeResponse]
    # Outdoor rides that could be given to a bike all at once.
    rides_without_bike: int


class NewBike(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    distance_before: Before = 0


class BikeChanges(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    name: Name = ""
    distance_before: Before = 0
    is_default: bool = False


class NewPart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    since: Since
    every: Every | None = None


class PartChanges(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    name: Name = ""
    since: Since = date.min
    every: Every | None = None
