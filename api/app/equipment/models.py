import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, Double, ForeignKey, Index, Text, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class Equipment(Timestamped, Base):
    """A bike, or a pair of shoes."""

    __tablename__ = "equipment"
    __table_args__ = (
        CheckConstraint("replace_after > 0", name="equipment_replace_after_check"),
        Index("equipment_user_idx", "user_id"),
        Index("equipment_default_idx", "user_id", "kind", unique=True, postgresql_where=text("is_default")),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # One of the kinds in sports.py.
    kind: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    # Metres gone that aren't in the app.
    distance_before: Mapped[float] = mapped_column(Double, server_default="0")
    # Metres until it's worn out. Empty only counts the distance.
    replace_after: Mapped[float | None] = mapped_column(Double)
    # New activities get this one.
    is_default: Mapped[bool] = mapped_column(server_default=false())
    # No longer used, but its activities keep it.
    is_retired: Mapped[bool] = mapped_column(server_default=false())


class EquipmentPart(Timestamped, Base):
    """Something that wears out, or needs doing every so often."""

    __tablename__ = "equipment_parts"
    __table_args__ = (
        CheckConstraint("every > 0", name="equipment_parts_every_check"),
        Index("equipment_parts_equipment_idx", "equipment_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    equipment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("equipment.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    # When it was new, or last done. Its distance is from the activities on or after this day.
    since: Mapped[date] = mapped_column(Date)
    # Metres between each time it needs doing. Empty only counts the distance.
    every: Mapped[float | None] = mapped_column(Double)
