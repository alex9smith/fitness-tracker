from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def check_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (KeyError, ValueError, OSError) as error:
        raise ValueError("Unknown timezone") from error
    return name


Units = Literal["km", "mi"]
WeekStart = Annotated[int, Field(ge=0, le=6)]
Timezone = Annotated[str, AfterValidator(check_timezone)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    units: Units
    timezone: str | None
    week_start: WeekStart


class UserChanges(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    units: Units = "km"
    timezone: Timezone = "UTC"
    week_start: WeekStart = 0
