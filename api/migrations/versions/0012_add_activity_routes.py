"""Let activities follow a planned route"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("activities", sa.Column("route_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("activities_route_id_fkey", "activities", "routes", ["route_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_column("activities", "route_id")
