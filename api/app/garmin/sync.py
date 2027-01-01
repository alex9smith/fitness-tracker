"""Brings activities from Garmin Connect.

Garmin can't tell the app about a new activity, so the app asks every half an hour, or when the user does.
It runs inside the web server, which has to be one process (see docs/adr/001_architecture.md).
"""

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activities.models import Activity
from app.garmin.client import GarminActivity, GarminClient, GarminError, KeyRejected, RateLimited
from app.garmin.keys import KeyBox, KeyUnreadable
from app.garmin.models import GarminConnection, SkippedGarminActivity
from app.imports.parsed import ImportFailed
from app.imports.service import read_file, save_activity
from app.sports import SPORTS
from app.text import clean
from app.users.models import User

logger = logging.getLogger(__name__)

# A bike computer or watch can upload an activity long after it happened.
RECENT_DAYS = 30
PAGE_SIZE = 50
# Pages of old activities overlap, so that deleting one in Garmin Connect during the import can't hide another.
OVERLAP = 5
SECONDS_BETWEEN_LOOKS = 60


def find_unfinished(connection: GarminConnection) -> dict[str, int]:
    """Where the import of old activities is, for the sports that still have some."""
    offsets = {sport: connection.history.get(sport, 0) for sport in SPORTS}
    return {sport: offset for sport, offset in offsets.items() if offset is not None}


class Synchroniser:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        keys: KeyBox,
        interval: timedelta,
        url: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.sessions = sessions
        self.keys = keys
        self.interval = interval
        self.url = url
        self.transport = transport
        self.tasks: dict[uuid.UUID, asyncio.Task] = {}
        # Activities added by each user's current sync, or their last one since the server started.
        self.added: dict[uuid.UUID, int] = {}
        self.failed: dict[uuid.UUID, int] = {}

    def open_http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.url, timeout=60, transport=self.transport)

    async def check_key(self, key: str) -> None:
        """Raises a GarminError if Garmin doesn't accept it."""
        async with self.open_http() as http:
            await GarminClient(http, key).log_in()

    def is_running(self, user_id: uuid.UUID) -> bool:
        return user_id in self.tasks

    def start(self, user_id: uuid.UUID) -> None:
        """Does nothing if this user's sync is already running."""
        if user_id in self.tasks:
            return
        self.added[user_id] = self.failed[user_id] = 0
        task = asyncio.create_task(self._run(user_id))
        self.tasks[user_id] = task
        task.add_done_callback(lambda _: self.tasks.pop(user_id, None))

    async def stop(self, user_id: uuid.UUID) -> None:
        task = self.tasks.get(user_id)
        if task:
            task.cancel()
            await asyncio.wait([task])

    async def run_forever(self) -> None:
        """Looks every minute for users who are due, so that restarting the server doesn't put everyone off."""
        try:
            while True:
                try:
                    for user_id in await self.find_due():
                        self.start(user_id)
                except Exception:
                    # Such as when the database is restarting.
                    logger.exception("Couldn't look for users to sync")
                await asyncio.sleep(SECONDS_BETWEEN_LOOKS)
        finally:
            for user_id in list(self.tasks):
                await self.stop(user_id)

    async def find_due(self) -> list[uuid.UUID]:
        now = datetime.now(UTC)
        tried, paused = GarminConnection.last_tried_at, GarminConnection.paused_until
        query = select(GarminConnection.user_id).where(
            GarminConnection.key_rejected.is_(False),
            or_(tried.is_(None), tried <= now - self.interval),
            or_(paused.is_(None), paused <= now),
        )
        async with self.sessions() as session:
            return list(await session.scalars(query))

    async def _run(self, user_id: uuid.UUID) -> None:
        now = datetime.now(UTC)
        await self._save(user_id, last_tried_at=now, paused_until=None)
        result = {}
        try:
            await self._sync(user_id)
            failed = self.failed[user_id]
            message = f"{failed} of your activities couldn't be added. The server's log says why." if failed else None
            result = {"last_worked_at": datetime.now(UTC), "last_error": message}
        except (KeyRejected, KeyUnreadable) as error:
            result = {"key_rejected": True, "last_error": str(error)}
        except RateLimited as error:
            until = datetime.now(UTC) + timedelta(seconds=error.seconds)
            result = {"paused_until": until, "last_error": str(error)}
        except GarminError as error:
            result = {"last_error": str(error)}
        except Exception:
            logger.exception("A Garmin sync failed for user %s", user_id)
            result = {"last_error": "Something went wrong while getting your activities. The app will try again."}
        await self._save(user_id, **result)
        outcome = result["last_error"] or "worked"
        logger.info("Garmin sync for user %s added %d activities: %s", user_id, self.added[user_id], outcome)

    async def _save(self, user_id: uuid.UUID, **values) -> None:
        async with self.sessions() as session:
            await session.execute(update(GarminConnection).where(GarminConnection.user_id == user_id).values(**values))
            await session.commit()

    async def _sync(self, user_id: uuid.UUID) -> None:
        async with self.sessions() as session, self.open_http() as http:
            user = await session.get_one(User, user_id)
            connection = await session.get_one(GarminConnection, user_id)
            client = GarminClient(http, self.keys.decrypt(connection.encrypted_key))
            while True:
                # Looks for new activities before each page of old ones, because importing years of them takes a while.
                since = datetime.now(UTC).date() - timedelta(days=RECENT_DAYS)
                for sport in SPORTS:
                    offset = 0
                    while True:
                        page = await client.list_activities(sport, offset=offset, limit=PAGE_SIZE, since=since)
                        await self._import(session, client, user, sport, page)
                        if len(page) < PAGE_SIZE:
                            break
                        offset += PAGE_SIZE

                unfinished = find_unfinished(connection)
                if not unfinished:
                    return
                # Takes turns, so that the newest of every sport come first.
                sport = min(unfinished, key=unfinished.get)
                offset = unfinished[sport]
                page = await client.list_activities(sport, offset=offset, limit=PAGE_SIZE)
                await self._import(session, client, user, sport, page)
                is_last = len(page) < PAGE_SIZE
                connection.history = {**connection.history, sport: None if is_last else offset + PAGE_SIZE - OVERLAP}
                await session.commit()

    async def _import(
        self, session: AsyncSession, client: GarminClient, user: User, sport: str, page: list[GarminActivity]
    ) -> None:
        ids = [str(activity.id) for activity in page]
        known = set(
            await session.scalars(
                select(Activity.garmin_id).where(Activity.user_id == user.id, Activity.garmin_id.in_(ids))
            )
        )
        known |= set(
            await session.scalars(
                select(SkippedGarminActivity.garmin_id).where(
                    SkippedGarminActivity.user_id == user.id, SkippedGarminActivity.garmin_id.in_(ids)
                )
            )
        )
        # Ends the transaction, so that none is open during the downloads.
        await session.commit()
        for activity in page:
            if str(activity.id) in known:
                continue
            try:
                # Undoes only this activity if it fails.
                async with session.begin_nested():
                    await self._import_one(session, client, user, sport, activity)
            except GarminError, OperationalError, InterfaceError:
                # These would stop the other activities too.
                raise
            except Exception:
                logger.exception("Couldn't add Garmin activity %s", activity.id)
                self.failed[user.id] += 1
            await session.commit()

    async def _import_one(
        self, session: AsyncSession, client: GarminClient, user: User, sport: str, activity: GarminActivity
    ) -> None:
        garmin_id = str(activity.id)
        content = parsed = None
        data = await client.download(activity.id)
        if data:
            try:
                content, parsed = await read_file(data, sport)
                parsed.indoor = parsed.indoor or activity.is_indoor(sport)
            except ImportFailed as error:
                logger.warning("Using Garmin's summary of activity %s, because of its file: %s", garmin_id, error)
        parsed = parsed or activity.to_parsed(sport)
        if parsed is None:
            logger.warning("Left out activity %s, because Garmin gives no time for it", garmin_id)
            await self._skip(session, user, garmin_id)
            return

        name = clean(activity.name or "").strip() or None
        activity = await save_activity(session, user, parsed, "garmin", content=content, name=name, garmin_id=garmin_id)
        if activity:
            self.added[user.id] += 1
            return
        # The user uploaded this activity themselves, or Garmin has it twice. Either way, it isn't downloaded again.
        linked = await session.execute(
            update(Activity)
            .where(Activity.user_id == user.id, Activity.file_id == parsed.file_id, Activity.garmin_id.is_(None))
            .values(garmin_id=garmin_id)
        )
        if not linked.rowcount:
            await self._skip(session, user, garmin_id)

    async def _skip(self, session: AsyncSession, user: User, garmin_id: str) -> None:
        skipped = insert(SkippedGarminActivity).values(user_id=user.id, garmin_id=garmin_id)
        await session.execute(skipped.on_conflict_do_nothing())
