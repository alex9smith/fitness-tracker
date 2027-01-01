import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    REAL,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class Ride(Timestamped, Base):
    """Distances are in metres, times in seconds and speeds in metres per second."""

    __tablename__ = "rides"
    __table_args__ = (
        CheckConstraint("source IN ('garmin', 'upload', 'manual')", name="rides_source_check"),
        UniqueConstraint("user_id", "garmin_id", name="rides_garmin_id_key"),
        UniqueConstraint("user_id", "file_id", name="rides_file_id_key"),
        # For the timeline, months and goals, and for finding rides at the same time.
        Index("rides_user_local_start_idx", "user_id", "local_start", "id"),
        Index("rides_bike_idx", "bike_id", "local_start"),
        Index("rides_user_started_at_idx", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(Text)
    # Garmin Connect's ID. An uploaded ride gets one too, once a sync finds the same ride.
    garmin_id: Mapped[str | None] = mapped_column(Text)
    # Identifies the recording, so that one ride can't be added twice. See imports/fit.py.
    file_id: Mapped[str | None] = mapped_column(Text)

    bike_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bikes.id", ondelete="SET NULL"))

    name: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, server_default="")
    indoor: Mapped[bool]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The clock time where the ride was. Goals and months use it, so changing timezone never moves old rides.
    local_start: Mapped[datetime] = mapped_column(DateTime(timezone=False))

    # From start to finish, and without the pauses.
    duration: Mapped[int] = mapped_column(Integer)
    moving_time: Mapped[int] = mapped_column(Integer)
    distance: Mapped[float | None] = mapped_column(Double)
    ascent: Mapped[float | None] = mapped_column(REAL)
    average_speed: Mapped[float | None] = mapped_column(REAL)
    max_speed: Mapped[float | None] = mapped_column(REAL)
    average_heart_rate: Mapped[int | None] = mapped_column(Integer)
    max_heart_rate: Mapped[int | None] = mapped_column(Integer)
    average_cadence: Mapped[int | None] = mapped_column(Integer)
    average_power: Mapped[int | None] = mapped_column(Integer)
    calories: Mapped[int | None] = mapped_column(Integer)
    # A few [latitude, longitude] points, for the small picture in the timeline.
    route: Mapped[list[list[float]] | None] = mapped_column(JSONB(none_as_null=True))
    # The whole route, for the heatmap. See imports/path.py. Only loaded when it's asked for.
    path: Mapped[str | None] = mapped_column(Text, deferred=True)


class RideStreams(Base):
    """What was recorded during the ride. The arrays are the same length. One that would have no values is null."""

    __tablename__ = "ride_streams"

    ride_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.id", ondelete="CASCADE"), primary_key=True)
    # Seconds since the start.
    time: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    latitude: Mapped[list[float | None] | None] = mapped_column(ARRAY(Double))
    longitude: Mapped[list[float | None] | None] = mapped_column(ARRAY(Double))
    distance: Mapped[list[float | None] | None] = mapped_column(ARRAY(REAL))
    speed: Mapped[list[float | None] | None] = mapped_column(ARRAY(REAL))
    elevation: Mapped[list[float | None] | None] = mapped_column(ARRAY(REAL))
    heart_rate: Mapped[list[int | None] | None] = mapped_column(ARRAY(Integer))
    cadence: Mapped[list[int | None] | None] = mapped_column(ARRAY(Integer))
    power: Mapped[list[int | None] | None] = mapped_column(ARRAY(Integer))


class RideFile(Base):
    """The original file, unchanged."""

    __tablename__ = "ride_files"

    ride_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
