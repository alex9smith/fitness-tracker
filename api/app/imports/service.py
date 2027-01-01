"""Turns files into activities, wherever the files came from."""

import logging
from dataclasses import asdict
from datetime import UTC

from anyio import BrokenWorkerProcess, CapacityLimiter, fail_after, to_process
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.activities.models import Activity, ActivityFile, ActivityStreams
from app.activities.service import default_name, find_overlap
from app.equipment import service as equipment
from app.imports.file import find_kind, parse_file, unzip
from app.imports.parsed import MAX_FILE_SIZE, UNREADABLE, ImportFailed, ParsedActivity
from app.users.models import User
from app.users.service import timezone_of

logger = logging.getLogger(__name__)

# One at a time, so that a big import can't use the whole server.
one_at_a_time = CapacityLimiter(1)
SECONDS_TO_READ = 120


async def read_file(data: bytes, sport: str | None = None) -> tuple[bytes, ParsedActivity]:
    """The unzipped file and what's in it. Another process reads it, because it's slow and the site has to respond."""
    if len(data) > MAX_FILE_SIZE:
        raise ImportFailed("That file is too big.")
    content = unzip(data)
    async with one_at_a_time:
        try:
            with fail_after(SECONDS_TO_READ):
                # It has its own limit, which is never reached because of the one above.
                return content, await to_process.run_sync(parse_file, content, sport, cancellable=True)
        except (TimeoutError, BrokenWorkerProcess) as error:
            logger.warning("Reading a file failed: %s", type(error).__name__)
            raise ImportFailed(UNREADABLE) from error


async def save_activity(
    session: AsyncSession,
    user: User,
    parsed: ParsedActivity,
    source: str,
    *,
    content: bytes | None = None,
    name: str | None = None,
    garmin_id: str | None = None,
) -> Activity | None:
    """Adds the activity without committing it. Returns nothing if the user already has it."""
    values = asdict(parsed)
    streams = values.pop("streams")
    local_start = values.pop("local_start") or (
        parsed.started_at.replace(tzinfo=parsed.started_at.tzinfo or UTC)
        .astimezone(timezone_of(user))
        .replace(tzinfo=None)
    )
    # An upload and a sync can bring the same activity at the same moment, so the database decides which is first.
    activity = await session.scalar(
        insert(Activity)
        .values(
            **values,
            local_start=local_start,
            user_id=user.id,
            source=source,
            equipment_id=await equipment.find_default(session, user, parsed.sport, parsed.indoor),
            garmin_id=garmin_id,
            name=name or default_name(local_start, parsed.sport, parsed.indoor),
        )
        .on_conflict_do_nothing()
        .returning(Activity)
    )
    if activity is None:
        return None
    if streams:
        session.add(ActivityStreams(activity_id=activity.id, **streams))
    if content:
        session.add(ActivityFile(activity_id=activity.id, content=content))
    return activity


async def upload(session: AsyncSession, user: User, data: bytes, default_sport: str) -> Activity:
    """The default is for files that don't say which sport they are."""
    # Gives the database connection back while the file is read, which can take a while.
    await session.commit()
    content, parsed = await read_file(data)
    parsed.sport = parsed.sport or default_sport
    if find_kind(content) != "fit":
        # These don't say which recording they are, so a copy in another kind of file is only known by its time.
        overlap = await find_overlap(session, user, parsed.started_at, parsed.duration)
        if overlap:
            raise ImportFailed(f"You already have an activity at that time: {overlap.name}")
    activity = await save_activity(session, user, parsed, "upload", content=content)
    if activity is None:
        raise ImportFailed("You already have that activity.")
    await session.commit()
    return activity
