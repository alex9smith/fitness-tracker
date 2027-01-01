"""Add planned routes"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "routes",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("sport", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("waypoints", postgresql.JSONB(), nullable=False),
        sa.Column("legs", postgresql.JSONB(), nullable=False),
        sa.Column("distance", sa.Double(), nullable=False),
        sa.Column("ascent", sa.REAL(), nullable=True),
        sa.Column("descent", sa.REAL(), nullable=True),
        sa.Column("thumbnail", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("routes_user_idx", "routes", ["user_id", "updated_at"])


def downgrade() -> None:
    op.drop_table("routes")
