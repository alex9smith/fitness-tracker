"""Turns files into rides, wherever the files came from."""

import logging
from dataclasses import asdict
from datetime import UTC

from anyio import BrokenWorkerProcess, CapacityLimiter, fail_after, to_process
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.bikes import service as bikes
from app.imports.fit import MAX_FILE_SIZE, UNREADABLE, parse_fit, unzip
from app.imports.parsed import ImportFailed, ParsedRide
from app.rides.models import Ride, RideFile, RideStreams
from app.rides.service import default_name
from app.users.models import User
from app.users.service import timezone_of

logger = logging.getLogger(__name__)

# One at a time, so that a big import can't use the whole server.
one_at_a_time = CapacityLimiter(1)
SECONDS_TO_READ = 120


async def read_file(data: bytes) -> tuple[bytes, ParsedRide]:
    """The FIT file and what's in it. Reading it is slow, so another process does it and the site stays responsive."""
    if len(data) > MAX_FILE_SIZE:
        raise ImportFailed("That file is too big.")
    content = unzip(data)
    async with one_at_a_time:
        try:
            with fail_after(SECONDS_TO_READ):
                # It has its own limit, which is never reached because of the one above.
                return content, await to_process.run_sync(parse_fit, content, cancellable=True)
        except (TimeoutError, BrokenWorkerProcess) as error:
            logger.warning("Reading a file failed: %s", type(error).__name__)
            raise ImportFailed(UNREADABLE) from error


async def save_ride(
    session: AsyncSession,
    user: User,
    parsed: ParsedRide,
    source: str,
    *,
    content: bytes | None = None,
    name: str | None = None,
    garmin_id: str | None = None,
) -> Ride | None:
    """Adds the ride without committing it. Returns nothing if the user already has it."""
    values = asdict(parsed)
    streams = values.pop("streams")
    local_start = values.pop("local_start") or (
        parsed.started_at.replace(tzinfo=parsed.started_at.tzinfo or UTC)
        .astimezone(timezone_of(user))
        .replace(tzinfo=None)
    )
    # An upload and a sync can bring the same ride at the same moment, so the database decides which is first.
    ride = await session.scalar(
        insert(Ride)
        .values(
            **values,
            local_start=local_start,
            user_id=user.id,
            source=source,
            bike_id=await bikes.find_default(session, user, parsed.indoor),
            garmin_id=garmin_id,
            name=name or default_name(local_start, parsed.indoor),
        )
        .on_conflict_do_nothing()
        .returning(Ride)
    )
    if ride is None:
        return None
    if streams:
        session.add(RideStreams(ride_id=ride.id, **streams))
    if content:
        session.add(RideFile(ride_id=ride.id, content=content))
    return ride


async def upload(session: AsyncSession, user: User, data: bytes) -> Ride:
    # Gives the database connection back while the file is read, which can take a while.
    await session.commit()
    content, parsed = await read_file(data)
    ride = await save_ride(session, user, parsed, "upload", content=content)
    if ride is None:
        raise ImportFailed("You already have that ride.")
    await session.commit()
    return ride
