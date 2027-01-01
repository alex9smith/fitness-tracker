"""Rename bikes to equipment, which can also be shoes"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

# The table they're on once renamed, and both names.
CONSTRAINTS = [
    ("equipment", "bikes_pkey", "equipment_pkey"),
    ("equipment", "bikes_user_id_fkey", "equipment_user_id_fkey"),
    ("equipment_parts", "bike_parts_pkey", "equipment_parts_pkey"),
    ("equipment_parts", "bike_parts_bike_id_fkey", "equipment_parts_equipment_id_fkey"),
    ("equipment_parts", "bike_parts_every_check", "equipment_parts_every_check"),
    ("activities", "activities_bike_id_fkey", "activities_equipment_id_fkey"),
]
INDEXES = [
    ("bikes_user_idx", "equipment_user_idx"),
    ("bike_parts_bike_idx", "equipment_parts_equipment_idx"),
    ("activities_bike_idx", "activities_equipment_idx"),
]


def upgrade() -> None:
    op.rename_table("bikes", "equipment")
    op.rename_table("bike_parts", "equipment_parts")
    op.alter_column("equipment_parts", "bike_id", new_column_name="equipment_id")
    op.alter_column("activities", "bike_id", new_column_name="equipment_id")
    for table, old, new in CONSTRAINTS:
        op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {old} TO {new}")
    for old, new in INDEXES:
        op.execute(f"ALTER INDEX {old} RENAME TO {new}")

    # Everything so far was a bike.
    op.add_column("equipment", sa.Column("kind", sa.Text(), server_default="bike", nullable=False))
    op.alter_column("equipment", "kind", server_default=None)
    op.add_column("equipment", sa.Column("replace_after", sa.Double(), nullable=True))
    op.create_check_constraint("equipment_replace_after_check", "equipment", "replace_after > 0")
    op.add_column("equipment", sa.Column("is_retired", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.drop_index("bikes_default_idx", "equipment")
    op.create_index(
        "equipment_default_idx", "equipment", ["user_id", "kind"], unique=True, postgresql_where=sa.text("is_default")
    )


def downgrade() -> None:
    """Deletes everything that isn't a bike, because there is nowhere to keep it."""
    op.execute("DELETE FROM equipment WHERE kind <> 'bike'")
    op.drop_index("equipment_default_idx", "equipment")
    op.create_index("bikes_default_idx", "equipment", ["user_id"], unique=True, postgresql_where=sa.text("is_default"))
    op.drop_column("equipment", "is_retired")
    op.drop_column("equipment", "replace_after")
    op.drop_column("equipment", "kind")

    for old, new in INDEXES:
        op.execute(f"ALTER INDEX {new} RENAME TO {old}")
    for table, old, new in CONSTRAINTS:
        op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {new} TO {old}")
    op.alter_column("activities", "equipment_id", new_column_name="bike_id")
    op.alter_column("equipment_parts", "equipment_id", new_column_name="bike_id")
    op.rename_table("equipment_parts", "bike_parts")
    op.rename_table("equipment", "bikes")
