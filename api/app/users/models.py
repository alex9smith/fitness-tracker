import uuid

from sqlalchemy import CheckConstraint, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class User(Timestamped, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("units IN ('km', 'mi')", name="users_units_check"),
        CheckConstraint("week_start BETWEEN 0 AND 6", name="users_week_start_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    email: Mapped[str] = mapped_column(Text, unique=True)
    units: Mapped[str] = mapped_column(Text, server_default="km")
    # Empty until the frontend fills it in from the browser, on the first visit.
    timezone: Mapped[str | None] = mapped_column(Text)
    # 0 is Monday, as in Python.
    week_start: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    # For heart rate zones, in beats a minute. Empty until the user sets it.
    max_heart_rate: Mapped[int | None] = mapped_column(SmallInteger)
    # Like places/schemas.py's Place. It's only used to plan routes.
    home: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
