import uuid

from sqlalchemy import REAL, Double, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class Route(Timestamped, Base):
    """A planned route. Distances are in metres."""

    __tablename__ = "routes"
    __table_args__ = (Index("routes_user_idx", "user_id", "updated_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # One of the names in sports.py. It decides which roads and paths the route can use.
    sport: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    # What the user chose, like schemas.py's Waypoint.
    waypoints: Mapped[list[dict]] = mapped_column(JSONB)
    # The way from each waypoint to the next, as [latitude, longitude, elevation] points. Kept so that a route stays the
    # same when the service that planned it changes. Only loaded when it's asked for.
    legs: Mapped[list[list[list[float | None]]]] = mapped_column(JSONB, deferred=True)
    distance: Mapped[float] = mapped_column(Double)
    # Empty if the elevation isn't known.
    ascent: Mapped[float | None] = mapped_column(REAL)
    descent: Mapped[float | None] = mapped_column(REAL)
    # A few [latitude, longitude] points, for the small picture in lists.
    thumbnail: Mapped[list[list[float]] | None] = mapped_column(JSONB(none_as_null=True))
