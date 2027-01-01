import uuid
from typing import Literal

from pydantic import BaseModel, NaiveDatetime

from app.goals.schemas import GoalStreak


class Totals(BaseModel):
    """Distances and climbing are in metres, and times in seconds."""

    rides: int
    distance: float
    moving_time: int
    ascent: float


class YearTotals(Totals):
    year: int
    # The distance in each month, from January.
    months: list[float]


class Record(BaseModel):
    """The ride that did the most of something. The value is in metres, seconds or metres per second."""

    kind: Literal["distance", "moving_time", "ascent", "average_speed", "max_speed"]
    value: float
    ride_id: uuid.UUID
    name: str
    local_start: NaiveDatetime


class Streak(BaseModel):
    current: int
    longest: int


class Stats(BaseModel):
    totals: Totals
    # Newest first, without the years that have no rides.
    years: list[YearTotals]
    records: list[Record]
    # Weeks in a row with a ride.
    weeks: Streak
    goals: list[GoalStreak]
