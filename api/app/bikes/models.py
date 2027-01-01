import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, Double, ForeignKey, Index, Text, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class Bike(Timestamped, Base):
    __tablename__ = "bikes"
    __table_args__ = (
        Index("bikes_user_idx", "user_id"),
        Index("bikes_default_idx", "user_id", unique=True, postgresql_where=text("is_default")),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    # Metres ridden that aren't in the app.
    distance_before: Mapped[float] = mapped_column(Double, server_default="0")
    # New outdoor activities get this bike.
    is_default: Mapped[bool] = mapped_column(server_default=false())


class BikePart(Timestamped, Base):
    """Something that wears out, or needs doing every so often."""

    __tablename__ = "bike_parts"
    __table_args__ = (
        CheckConstraint("every > 0", name="bike_parts_every_check"),
        Index("bike_parts_bike_idx", "bike_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    bike_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bikes.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    # When it was new, or last done. Its distance is from the activities on or after this day.
    since: Mapped[date] = mapped_column(Date)
    # Metres between each time it needs doing. Empty only counts the distance.
    every: Mapped[float | None] = mapped_column(Double)
