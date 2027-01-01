"""Create bikes and their parts"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "bikes",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("distance_before", sa.Double(), server_default="0", nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("bikes_user_idx", "bikes", ["user_id"])
    op.create_index("bikes_default_idx", "bikes", ["user_id"], unique=True, postgresql_where=sa.text("is_default"))
    op.create_table(
        "bike_parts",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("bike_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("since", sa.Date(), nullable=False),
        sa.Column("every", sa.Double(), nullable=True),
        *timestamps(),
        sa.CheckConstraint("every > 0", name="bike_parts_every_check"),
        sa.ForeignKeyConstraint(["bike_id"], ["bikes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("bike_parts_bike_idx", "bike_parts", ["bike_id"])
    op.add_column("rides", sa.Column("bike_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("rides_bike_id_fkey", "rides", "bikes", ["bike_id"], ["id"], ondelete="SET NULL")
    op.create_index("rides_bike_idx", "rides", ["bike_id", "local_start"])


def downgrade() -> None:
    op.drop_index("rides_bike_idx", "rides")
    op.drop_constraint("rides_bike_id_fkey", "rides")
    op.drop_column("rides", "bike_id")
    op.drop_table("bike_parts")
    op.drop_table("bikes")
