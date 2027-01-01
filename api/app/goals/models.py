import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, Double, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, Timestamped


class Goal(Timestamped, Base):
    """A goal from a date onwards, until the next row for the same thing. Past periods keep the goal they had."""

    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint("period IN ('week', 'month', 'year')", name="goals_period_check"),
        CheckConstraint("metric IN ('activities', 'distance')", name="goals_metric_check"),
        CheckConstraint("target > 0", name="goals_target_check"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    sport: Mapped[str] = mapped_column(Text, primary_key=True)
    period: Mapped[str] = mapped_column(Text, primary_key=True)
    metric: Mapped[str] = mapped_column(Text, primary_key=True)
    starts_on: Mapped[date] = mapped_column(Date, primary_key=True)
    # A number of activities, or metres. Empty means there is no goal from then on.
    target: Mapped[float | None] = mapped_column(Double)
