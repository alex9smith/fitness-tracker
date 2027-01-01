from alembic import context
from sqlalchemy import create_engine

import app.activities.models
import app.equipment.models
import app.garmin.models
import app.goals.models
import app.routes.models
import app.users.models  # noqa: F401
from app.config import get_settings
from app.db import Base

# Tests pass their own database.
url = context.config.attributes.get("database_url") or get_settings().database_url

with create_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
