"""Rename rides to activities, which each have a sport"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

TABLES = {
    "rides": "activities",
    "ride_streams": "activity_streams",
    "ride_files": "activity_files",
    "skipped_garmin_rides": "skipped_garmin_activities",
}
CONSTRAINTS = {
    "rides": ["pkey", "user_id_fkey", "bike_id_fkey", "garmin_id_key", "file_id_key", "source_check"],
    "ride_streams": ["pkey", "ride_id_fkey"],
    "ride_files": ["pkey", "ride_id_fkey"],
}
INDEXES = ["user_local_start_idx", "bike_idx", "user_started_at_idx"]


def rename(tables: dict[str, str], column: str, new_column: str) -> None:
    for old, new in tables.items():
        op.rename_table(old, new)
        for name in CONSTRAINTS.get(old, CONSTRAINTS.get(new, [])):
            name = name.replace("ride_id", column)
            op.execute(f"ALTER TABLE {new} RENAME CONSTRAINT {old}_{name} TO {new}_{name.replace(column, new_column)}")
    old, new = next(iter(tables.items()))
    for name in INDEXES:
        op.execute(f"ALTER INDEX {old}_{name} RENAME TO {new}_{name}")


def upgrade() -> None:
    rename(TABLES, "ride_id", "activity_id")
    op.alter_column("activity_streams", "ride_id", new_column_name="activity_id")
    op.alter_column("activity_files", "ride_id", new_column_name="activity_id")
    op.alter_column("activities", "route", new_column_name="thumbnail")
    # Everything so far was cycling.
    op.add_column("activities", sa.Column("sport", sa.Text(), server_default="cycling", nullable=False))
    op.alter_column("activities", "sport", server_default=None)

    op.add_column("goals", sa.Column("sport", sa.Text(), server_default="cycling", nullable=False))
    op.alter_column("goals", "sport", server_default=None)
    op.drop_constraint("goals_pkey", "goals")
    op.create_primary_key("goals_pkey", "goals", ["user_id", "sport", "period", "metric", "starts_on"])
    op.drop_constraint("goals_metric_check", "goals")
    op.execute("UPDATE goals SET metric = 'activities' WHERE metric = 'rides'")
    op.create_check_constraint("goals_metric_check", "goals", "metric IN ('activities', 'distance')")

    op.add_column("garmin_connections", sa.Column("history", postgresql.JSONB(), server_default="{}", nullable=False))
    op.execute("UPDATE garmin_connections SET history = jsonb_build_object('cycling', history_offset)")
    op.drop_column("garmin_connections", "history_offset")


def downgrade() -> None:
    """Deletes everything that isn't cycling, because there is nowhere to keep it."""
    op.add_column("garmin_connections", sa.Column("history_offset", sa.Integer(), server_default="0", nullable=True))
    op.execute("UPDATE garmin_connections SET history_offset = (history->>'cycling')::int WHERE history ? 'cycling'")
    op.drop_column("garmin_connections", "history")

    op.execute("DELETE FROM goals WHERE sport <> 'cycling'")
    op.drop_constraint("goals_metric_check", "goals")
    op.execute("UPDATE goals SET metric = 'rides' WHERE metric = 'activities'")
    op.create_check_constraint("goals_metric_check", "goals", "metric IN ('rides', 'distance')")
    op.drop_constraint("goals_pkey", "goals")
    op.drop_column("goals", "sport")
    op.create_primary_key("goals_pkey", "goals", ["user_id", "period", "metric", "starts_on"])

    op.execute("DELETE FROM activities WHERE sport <> 'cycling'")
    op.drop_column("activities", "sport")
    op.alter_column("activities", "thumbnail", new_column_name="route")
    op.alter_column("activity_streams", "activity_id", new_column_name="ride_id")
    op.alter_column("activity_files", "activity_id", new_column_name="ride_id")
    rename({new: old for old, new in TABLES.items()}, "activity_id", "ride_id")
