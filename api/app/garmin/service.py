"""Connecting to Garmin, and what the user sees about it. The sync itself is in sync.py."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.garmin.models import GarminConnection
from app.garmin.schemas import GarminStatus, NewConnection
from app.garmin.sync import Synchroniser, find_unfinished
from app.users.models import User
from app.users.service import today

TIME_BETWEEN_REQUESTS = timedelta(minutes=1)


class CantSync(Exception):
    """The message is shown to the user."""


async def find_connection(session: AsyncSession, user: User) -> GarminConnection | None:
    # The sync changes it in another session, so this always reads it again.
    return await session.get(GarminConnection, user.id, populate_existing=True)


async def get_status(session: AsyncSession, sync: Synchroniser, user: User) -> GarminStatus:
    connection = await find_connection(session, user)
    if connection is None:
        return GarminStatus(connected=False)
    return GarminStatus(
        connected=True,
        syncing=sync.is_running(user.id),
        activities_added=sync.added.get(user.id, 0),
        importing_history=bool(find_unfinished(connection)),
        needs_new_key=connection.key_rejected,
        key_expires_on=connection.key_expires_on,
        key_days_left=connection.key_expires_on and (connection.key_expires_on - today(user)).days,
        last_worked_at=connection.last_worked_at,
        last_error=connection.last_error,
    )


async def connect(session: AsyncSession, sync: Synchroniser, user: User, new: NewConnection) -> None:
    """Saves the key if Garmin accepts it. Replacing a key carries on from where the old one got to."""
    key = new.key.get_secret_value()
    await sync.check_key(key)
    await sync.stop(user.id)
    values = {
        "encrypted_key": sync.keys.encrypt(key),
        "key_expires_on": today(user) + timedelta(days=new.valid_days) if new.valid_days else None,
        "key_rejected": False,
        "last_error": None,
        "paused_until": None,
    }
    await session.execute(
        insert(GarminConnection)
        .values(user_id=user.id, **values)
        .on_conflict_do_update(index_elements=[GarminConnection.user_id], set_=values)
    )
    await session.commit()
    sync.start(user.id)


async def disconnect(session: AsyncSession, sync: Synchroniser, user: User) -> None:
    """Forgets the key. The activities stay."""
    await sync.stop(user.id)
    connection = await find_connection(session, user)
    if connection:
        await session.delete(connection)
        await session.commit()


async def sync_now(session: AsyncSession, sync: Synchroniser, user: User) -> None:
    if sync.is_running(user.id):
        return
    connection = await find_connection(session, user)
    if connection is None:
        raise CantSync("Connect to Garmin in Settings first.")
    if connection.key_rejected:
        raise CantSync("Add a new Garmin key in Settings first.")
    now = datetime.now(UTC)
    if connection.paused_until and connection.paused_until > now:
        minutes = (connection.paused_until - now) // timedelta(minutes=1) + 1
        raise CantSync(f"Garmin asked the app to slow down. Try again in {minutes} min.")
    if connection.last_tried_at and now - connection.last_tried_at < TIME_BETWEEN_REQUESTS:
        raise CantSync("The app checked less than a minute ago. Try again shortly.")
    sync.start(user.id)
