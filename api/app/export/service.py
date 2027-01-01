"""Everything that the app has about a user, as files that other programs can open."""

import csv
import io
import tempfile
import zipfile
from collections.abc import Iterable
from typing import IO

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.activities.models import Activity, ActivityFile
from app.bikes.service import get_bikes
from app.goals.service import get_all_goals
from app.imports.file import find_kind
from app.places.schemas import Place
from app.routes.gpx import build_gpx
from app.routes.service import get_all_routes
from app.users.models import User
from app.users.schemas import UserResponse

ACTIVITY_COLUMNS = [
    "id",
    "source",
    "sport",
    "name",
    "notes",
    "indoor",
    "started_at",
    "local_start",
    "duration",
    "moving_time",
    "distance",
    "ascent",
    "average_speed",
    "max_speed",
    "average_heart_rate",
    "max_heart_rate",
    "average_cadence",
    "average_power",
    "calories",
    # Matches routes.csv.
    "route_id",
]
README = """Your data from Fitness tracker.

- activities.csv, goals.csv, bikes.csv, parts.csv, routes.csv and settings.csv open in any spreadsheet.
- routes has each planned route as a GPX file. Their names are the IDs in routes.csv.
- activities has the original file of each activity that had one. Their names start with its date and end with its ID.

Distances and climbing are in metres, times in seconds and speeds in metres per second.
The cadence of a run is the steps of one foot in a minute.
Your Garmin key isn't included.
"""


def make_csv(columns: list[str], rows: Iterable[Iterable]) -> str:
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(columns)
    writer.writerows([protect(value) for value in row] for row in rows)
    return text.getvalue()


def protect(value: object) -> object:
    """Stops a spreadsheet from running text as a formula. A name can come from Garmin Connect or a shared file."""
    return f"'{value}" if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


async def make_export(session: AsyncSession, user: User) -> IO[bytes]:
    """A ZIP file. It's on the disk, because years of activities wouldn't fit in memory. Closing it deletes it."""
    output = tempfile.TemporaryFile()  # noqa: SIM115
    try:
        await write_export(session, user, output)
    except BaseException:
        output.close()
        raise
    output.seek(0)
    return output


async def write_export(session: AsyncSession, user: User, output: IO[bytes]) -> None:
    activities = (
        await session.scalars(select(Activity).where(Activity.user_id == user.id).order_by(Activity.local_start))
    ).all()
    bikes = (await get_bikes(session, user)).bikes
    bike_names = {bike.id: bike.name for bike in bikes}
    goals = await get_all_goals(session, user)
    settings = UserResponse.model_validate(user).model_dump()
    home = settings.pop("home") or {}
    settings |= {f"home_{name}": home.get(name) for name in Place.model_fields}
    routes = await get_all_routes(session, user)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", README)
        rows = (
            [*(getattr(activity, name) for name in ACTIVITY_COLUMNS), bike_names.get(activity.bike_id)]
            for activity in activities
        )
        archive.writestr("activities.csv", make_csv([*ACTIVITY_COLUMNS, "bike"], rows))
        archive.writestr("settings.csv", make_csv(list(settings), [settings.values()]))
        columns = ["sport", "period", "metric", "starts_on", "target"]
        archive.writestr("goals.csv", make_csv(columns, ([getattr(goal, name) for name in columns] for goal in goals)))
        columns = ["name", "distance_before", "distance", "rides"]
        archive.writestr("bikes.csv", make_csv(columns, ([getattr(bike, name) for name in columns] for bike in bikes)))
        columns = ["name", "since", "every", "distance"]
        parts = ([bike.name, *(getattr(part, name) for name in columns)] for bike in bikes for part in bike.parts)
        archive.writestr("parts.csv", make_csv(["bike", *columns], parts))

        columns = ["id", "name", "sport", "distance", "ascent", "descent"]
        archive.writestr(
            "routes.csv", make_csv(columns, ([getattr(route, name) for name in columns] for route in routes))
        )
        for route in routes:
            await run_in_threadpool(archive.writestr, f"routes/{route.id}.gpx", build_gpx(route.name, route.legs))

        # One at a time, because together they can be very large.
        for activity in activities:
            content = await session.scalar(select(ActivityFile.content).where(ActivityFile.activity_id == activity.id))
            if content:
                name = f"activities/{activity.local_start:%Y-%m-%d} {activity.id}.{find_kind(content)}"
                # Compressing is slow enough to hold up other requests.
                await run_in_threadpool(archive.writestr, name, content)
