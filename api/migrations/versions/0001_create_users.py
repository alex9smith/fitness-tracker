"""Create users"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    now = sa.text("now()")
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("units", sa.Text(), server_default="km", nullable=False),
        sa.Column("timezone", sa.Text()),
        sa.Column("week_start", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.CheckConstraint("units IN ('km', 'mi')", name="users_units_check"),
        sa.CheckConstraint("week_start BETWEEN 0 AND 6", name="users_week_start_check"),
    )


def downgrade() -> None:
    op.drop_table("users")
