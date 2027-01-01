"""Create rides"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rides",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("garmin_id", sa.Text(), nullable=True),
        sa.Column("file_id", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("indoor", sa.Boolean(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("local_start", sa.DateTime(), nullable=False),
        sa.Column("duration", sa.Integer(), nullable=False),
        sa.Column("moving_time", sa.Integer(), nullable=False),
        sa.Column("distance", sa.Double(), nullable=True),
        sa.Column("ascent", sa.REAL(), nullable=True),
        sa.Column("average_speed", sa.REAL(), nullable=True),
        sa.Column("max_speed", sa.REAL(), nullable=True),
        sa.Column("average_heart_rate", sa.Integer(), nullable=True),
        sa.Column("max_heart_rate", sa.Integer(), nullable=True),
        sa.Column("average_cadence", sa.Integer(), nullable=True),
        sa.Column("average_power", sa.Integer(), nullable=True),
        sa.Column("calories", sa.Integer(), nullable=True),
        sa.Column("route", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("source IN ('garmin', 'upload', 'manual')", name="rides_source_check"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "file_id", name="rides_file_id_key"),
        sa.UniqueConstraint("user_id", "garmin_id", name="rides_garmin_id_key"),
    )
    op.create_index("rides_user_local_start_idx", "rides", ["user_id", "local_start", "id"], unique=False)
    op.create_index("rides_user_started_at_idx", "rides", ["user_id", "started_at"], unique=False)
    op.create_table(
        "ride_files",
        sa.Column("ride_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(["ride_id"], ["rides.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("ride_id"),
    )
    op.create_table(
        "ride_streams",
        sa.Column("ride_id", sa.Uuid(), nullable=False),
        sa.Column("time", sa.ARRAY(sa.Integer()), nullable=False),
        sa.Column("latitude", sa.ARRAY(sa.Double()), nullable=True),
        sa.Column("longitude", sa.ARRAY(sa.Double()), nullable=True),
        sa.Column("distance", sa.ARRAY(sa.REAL()), nullable=True),
        sa.Column("speed", sa.ARRAY(sa.REAL()), nullable=True),
        sa.Column("elevation", sa.ARRAY(sa.REAL()), nullable=True),
        sa.Column("heart_rate", sa.ARRAY(sa.Integer()), nullable=True),
        sa.Column("cadence", sa.ARRAY(sa.Integer()), nullable=True),
        sa.Column("power", sa.ARRAY(sa.Integer()), nullable=True),
        sa.ForeignKeyConstraint(["ride_id"], ["rides.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("ride_id"),
    )


def downgrade() -> None:
    op.drop_table("ride_streams")
    op.drop_table("ride_files")
    op.drop_index("rides_user_started_at_idx", table_name="rides")
    op.drop_index("rides_user_local_start_idx", table_name="rides")
    op.drop_table("rides")
