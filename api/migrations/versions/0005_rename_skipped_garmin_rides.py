"""Rename deleted_garmin_rides, which now also has rides that can't be added"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.rename_table("deleted_garmin_rides", "skipped_garmin_rides")


def downgrade() -> None:
    op.rename_table("skipped_garmin_rides", "deleted_garmin_rides")
