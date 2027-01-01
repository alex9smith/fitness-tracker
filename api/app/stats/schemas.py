import uuid
from typing import Literal

from pydantic import BaseModel, NaiveDatetime

from app.goals.schemas import GoalStreak


class Totals(BaseModel):
    """Distances and climbing are in metres, and times in seconds."""

    activities: int
    distance: float
    moving_time: int
    ascent: float


class YearTotals(Totals):
    year: int
    # The distance in each month, from January.
    months: list[float]


class Record(BaseModel):
    """The activity that did the most of something. The value is in metres, seconds or metres per second."""

    kind: Literal["distance", "moving_time", "ascent", "average_speed", "max_speed"]
    value: float
    activity_id: uuid.UUID
    name: str
    local_start: NaiveDatetime


class Streak(BaseModel):
    current: int
    longest: int


class Stats(BaseModel):
    """For one sport."""

    # The shortest activity that can have the fastest average.
    speed_record_distance: int
    totals: Totals
    # Newest first: the years that have activities, and this year. Empty if there are no activities at all.
    years: list[YearTotals]
    records: list[Record]
    # Weeks in a row with an activity.
    weeks: Streak
    goals: list[GoalStreak]
