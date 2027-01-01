from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.sports import SportName

Period = Literal["week", "month", "year"]
Metric = Literal["activities", "distance"]


class Progress(BaseModel):
    """What was done in one week, month or year. A target is null if there was no goal."""

    first_day: date
    last_day: date
    activities: int
    activities_target: float | None
    # In metres.
    distance: float
    distance_target: float | None


class PeriodGoals(BaseModel):
    period: Period
    current: Progress
    # Including today.
    days_left: int
    # Newest first.
    past: list[Progress]


class SportGoals(BaseModel):
    sport: SportName
    # Whether the user has done this sport, or has a goal for it.
    is_used: bool
    periods: list[PeriodGoals]


class GoalStreak(BaseModel):
    """How many periods in a row met the goal they had."""

    period: Period
    metric: Metric
    current: int
    longest: int


class GoalChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A number of activities, or metres. Null removes the goal.
    target: Annotated[float, Field(gt=0, le=1_000_000_000, allow_inf_nan=False)] | None
