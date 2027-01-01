"""Add users.max_heart_rate"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("max_heart_rate", sa.SmallInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "max_heart_rate")
