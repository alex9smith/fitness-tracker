import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class GarminConnection(Timestamped, Base):
    __tablename__ = "garmin_connections"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    encrypted_key: Mapped[str] = mapped_column(Text)
    # Garmin doesn't say, so the user does. Empty if they don't know.
    key_expires_on: Mapped[date | None] = mapped_column(Date)
    # Nothing is checked after Garmin refuses the key, until there is a new one.
    key_rejected: Mapped[bool] = mapped_column(Boolean, server_default="false")

    last_tried_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_worked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    # Garmin asked for no more requests before this.
    paused_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # How far down Garmin's list of old activities the import is, for each sport. Null once it has reached the end.
    # A sport that isn't here hasn't started, so adding one to the app gets its history too.
    history: Mapped[dict[str, int | None]] = mapped_column(JSONB, server_default="{}")


class SkippedGarminActivity(Base):
    """An activity that syncs leave alone: one that the user deleted here, or that can't be added."""

    __tablename__ = "skipped_garmin_activities"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    garmin_id: Mapped[str] = mapped_column(Text, primary_key=True)
