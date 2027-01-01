import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, NaiveDatetime, StringConstraints

from app.sports import SportName
from app.text import storable

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(storable)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10_000), AfterValidator(storable)]
Seconds = Annotated[int, Field(gt=0, le=7 * 24 * 3600)]
Metres = Annotated[float, Field(gt=0, le=5_000_000, allow_inf_nan=False)]
Ascent = Annotated[float, Field(ge=0, le=100_000, allow_inf_nan=False)]
HeartRate = Annotated[int, Field(ge=20, le=255)]
Calories = Annotated[int, Field(ge=0, le=50_000)]


def check_year(time: datetime) -> datetime:
    if not 1900 <= time.year <= 2200:
        raise ValueError("Not a sensible date")
    return time


class ActivitySummary(BaseModel):
    """Distances are in metres, times in seconds and speeds in metres per second."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: Literal["garmin", "upload", "manual"]
    sport: SportName
    name: str
    indoor: bool
    started_at: AwareDatetime
    local_start: NaiveDatetime
    duration: int
    moving_time: int
    distance: float | None
    ascent: float | None
    average_speed: float | None
    average_heart_rate: int | None
    thumbnail: list[list[float]] | None


class ActivityDetails(ActivitySummary):
    equipment_id: uuid.UUID | None
    route_id: uuid.UUID | None
    notes: str
    max_speed: float | None
    max_heart_rate: int | None
    average_cadence: int | None
    average_power: int | None
    calories: int | None


class HeartRateZone(BaseModel):
    # 0 is below zone 1.
    number: int
    # In beats a minute.
    starts_at: int
    seconds: int


class ActivityRecording(BaseModel):
    """Lists of the same length. One is null if nothing recorded it, and all are if the activity has no recording.

    An activity that was added by hand with a planned route only has the latitude and longitude.
    """

    # Seconds since the start.
    time: list[int]
    latitude: list[float | None] | None = None
    longitude: list[float | None] | None = None
    distance: list[float | None] | None = None
    speed: list[float | None] | None = None
    elevation: list[float | None] | None = None
    heart_rate: list[int | None] | None = None
    # Empty if there is no heart rate, or the user hasn't set their highest one.
    zones: list[HeartRateZone] = []


class ActivityPage(BaseModel):
    activities: list[ActivitySummary]
    # Ask for activities before this one to get the next page. Empty on the last page.
    next: uuid.UUID | None


class ActivityPath(BaseModel):
    """Where an activity went."""

    sport: SportName
    local_start: NaiveDatetime
    # In Google's encoded polyline format, with 5 decimal places.
    path: str


class SportTotal(BaseModel):
    sport: SportName
    activities: int
    distance: float
    moving_time: int


class MonthTotal(BaseModel):
    # The first day of the month.
    month: NaiveDatetime
    # Without the ones that had no activities.
    sports: list[SportTotal]


class NewActivity(BaseModel):
    """An activity added by hand."""

    model_config = ConfigDict(extra="forbid")

    sport: SportName
    # One of the user's planned routes.
    route_id: uuid.UUID | None = None
    name: Name | None = None
    notes: Notes = ""
    indoor: bool = False
    # What the clock showed, in the user's timezone.
    local_start: Annotated[NaiveDatetime, AfterValidator(check_year)]
    moving_time: Seconds
    distance: Metres | None = None
    ascent: Ascent | None = None
    average_heart_rate: HeartRate | None = None
    calories: Calories | None = None
    # Adds it even if there is already an activity at that time.
    allow_overlap: bool = False


class ActivityChanges(BaseModel):
    """Only the fields that are sent change. The rest of a recorded activity comes from its file, so it can't change."""

    model_config = ConfigDict(extra="forbid")

    sport: SportName = "cycling"
    name: Name = ""
    notes: Notes = ""
    indoor: bool = False
    equipment_id: uuid.UUID | None = None


class ManualActivityChanges(ActivityChanges):
    route_id: uuid.UUID | None = None
    local_start: Annotated[NaiveDatetime, AfterValidator(check_year)] = datetime.min
    moving_time: Seconds = 1
    distance: Metres | None = None
    ascent: Ascent | None = None
    average_heart_rate: HeartRate | None = None
    calories: Calories | None = None
