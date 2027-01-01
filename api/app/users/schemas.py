from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.places.schemas import Place


def check_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (KeyError, ValueError, OSError) as error:
        raise ValueError("Unknown timezone") from error
    return name


Units = Literal["km", "mi"]
WeekStart = Annotated[int, Field(ge=0, le=6)]
MaxHeartRate = Annotated[int, Field(ge=100, le=240)]
Timezone = Annotated[str, AfterValidator(check_timezone)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    units: Units
    timezone: str | None
    week_start: WeekStart
    max_heart_rate: MaxHeartRate | None
    home: Place | None


class UserChanges(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    units: Units = "km"
    timezone: Timezone = "UTC"
    week_start: WeekStart = 0
    max_heart_rate: MaxHeartRate | None = None
    home: Place | None = None
