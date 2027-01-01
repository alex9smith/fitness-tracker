"""What every kind of import turns its data into."""

from dataclasses import dataclass, field
from datetime import datetime

MAX_FILE_SIZE = 25 * 1024 * 1024
# About 3 days, at one a second.
MAX_RECORDS = 250_000
UNREADABLE = "That file couldn't be read. It may be damaged, or not a FIT, GPX or TCX file."


class ImportFailed(Exception):
    """The message is shown to the user."""


@dataclass
class Streams:
    """Named like the columns of RideStreams."""

    time: list[int] = field(default_factory=list)
    latitude: list[float | None] | None = None
    longitude: list[float | None] | None = None
    distance: list[float | None] | None = None
    speed: list[float | None] | None = None
    elevation: list[float | None] | None = None
    heart_rate: list[int | None] | None = None
    cadence: list[int | None] | None = None
    power: list[int | None] | None = None


@dataclass
class ParsedRide:
    """Named like the columns of Ride."""

    started_at: datetime
    # Empty if the source doesn't say. The user's own timezone is used then.
    local_start: datetime | None
    duration: int
    moving_time: int
    indoor: bool = False
    file_id: str | None = None
    distance: float | None = None
    ascent: float | None = None
    average_speed: float | None = None
    max_speed: float | None = None
    average_heart_rate: int | None = None
    max_heart_rate: int | None = None
    average_cadence: int | None = None
    average_power: int | None = None
    calories: int | None = None
    route: list[list[float]] | None = None
    path: str | None = None
    streams: Streams | None = None
