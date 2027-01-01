import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.activities.schemas import Name
from app.sports import EquipmentKind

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


class ItemResponse(BaseModel):
    """Distances are in metres."""

    id: uuid.UUID
    kind: EquipmentKind
    name: str
    is_default: bool
    is_retired: bool
    distance_before: float
    # Including the distance before.
    distance: float
    replace_after: float | None
    activities: int
    parts: list[PartResponse]


class EquipmentResponse(BaseModel):
    equipment: list[ItemResponse]
    # For each kind, the activities that have none and could be given one all at once.
    without: dict[EquipmentKind, int]


class NewItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: EquipmentKind
    name: Name
    distance_before: Before = 0
    replace_after: Every | None = None


class ItemChanges(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    name: Name = ""
    distance_before: Before = 0
    replace_after: Every | None = None
    is_default: bool = False
    is_retired: bool = False


class AddActivities(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Empty adds them all.
    since: Since | None = None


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
