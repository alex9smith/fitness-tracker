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


class Activity(Timestamped, Base):
    """Distances are in metres, times in seconds and speeds in metres per second."""

    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint("source IN ('garmin', 'upload', 'manual')", name="activities_source_check"),
        UniqueConstraint("user_id", "garmin_id", name="activities_garmin_id_key"),
        UniqueConstraint("user_id", "file_id", name="activities_file_id_key"),
        # For the timeline, months and goals, and for finding activities at the same time.
        Index("activities_user_local_start_idx", "user_id", "local_start", "id"),
        Index("activities_equipment_idx", "equipment_id", "local_start"),
        Index("activities_user_started_at_idx", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(Text)
    # Garmin Connect's ID. An uploaded activity gets one too, once a sync finds the same activity.
    garmin_id: Mapped[str | None] = mapped_column(Text)
    # Identifies the recording, so that one activity can't be added twice. See imports/fit.py.
    file_id: Mapped[str | None] = mapped_column(Text)

    equipment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("equipment.id", ondelete="SET NULL"))

    # The planned route that the user chose. Its way is copied to path, so that changing the route later doesn't change
    # what they did.
    route_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("routes.id", ondelete="SET NULL"))

    # One of the names in sports.py.
    sport: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, server_default="")
    indoor: Mapped[bool]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The clock time where the activity was. Goals and months use it, so changing timezone never moves old activities.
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
    # Turns of the pedals, or of one foot, in a minute. Runners count both feet, so it's doubled when it's shown.
    average_cadence: Mapped[int | None] = mapped_column(Integer)
    average_power: Mapped[int | None] = mapped_column(Integer)
    calories: Mapped[int | None] = mapped_column(Integer)
    # A few [latitude, longitude] points, for the small picture in the timeline.
    thumbnail: Mapped[list[list[float]] | None] = mapped_column(JSONB(none_as_null=True))
    # Where it went, for the heatmap. See path.py. Only loaded when it's asked for.
    path: Mapped[str | None] = mapped_column(Text, deferred=True)


class ActivityStreams(Base):
    """What was recorded during the activity. The arrays are the same length. One that would have no values is null."""

    __tablename__ = "activity_streams"

    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True)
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


class ActivityFile(Base):
    """The original file, unchanged."""

    __tablename__ = "activity_files"

    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
