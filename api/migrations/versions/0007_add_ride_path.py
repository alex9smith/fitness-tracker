"""Add rides.path. Rides added before this have none, so they aren't on the heatmap"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("rides", sa.Column("path", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("rides", "path")
