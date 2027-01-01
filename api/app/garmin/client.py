"""Garmin's Personal API. Everything that depends on how it works is in this file.

Garmin has no full public documentation for it. This follows its own client:
https://github.com/garmin/connect-personal-api-python
"""

import asyncio
import logging
import time
from datetime import UTC, date, datetime
from typing import Any

import httpx
import jwt
from pydantic import BaseModel, Field, ValidationError

from app.imports.parsed import ParsedActivity
from app.sports import SPORTS

logger = logging.getLogger(__name__)

TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
LIST_PATH = "/activitylist-service/activities/search/activities"
FILE_PATH = "/download-service/files/activity"

# Garmin has rate limits but doesn't say what they are, so this stays well away from them.
SECONDS_BETWEEN_REQUESTS = 1
SECONDS_BEFORE_RETRIES = (2, 10)
DEFAULT_PAUSE = 15 * 60
LONGEST_PAUSE = 24 * 3600


class GarminError(Exception):
    """The message is shown to the user."""


class KeyRejected(GarminError):
    def __init__(self) -> None:
        super().__init__("Garmin didn't accept your key. It may have expired or been deleted, so add a new one.")


class RateLimited(GarminError):
    def __init__(self, seconds: int) -> None:
        super().__init__("Garmin asked the app to slow down, so it will try again later.")
        self.seconds = seconds


class GarminUnavailable(GarminError):
    def __init__(self) -> None:
        super().__init__("Garmin Connect isn't answering at the moment.")


class ActivityType(BaseModel):
    key: str | None = Field(None, alias="typeKey")


class GarminActivity(BaseModel):
    """What the list says about an activity. Only the ID is certain to be there."""

    id: int = Field(alias="activityId")
    name: str | None = Field(None, alias="activityName")
    type: ActivityType | None = Field(None, alias="activityType")
    start: datetime | None = Field(None, alias="startTimeGMT")
    local_start: datetime | None = Field(None, alias="startTimeLocal")
    duration: float | None = None
    elapsed: float | None = Field(None, alias="elapsedDuration")
    moving: float | None = Field(None, alias="movingDuration")
    distance: float | None = None
    ascent: float | None = Field(None, alias="elevationGain")
    average_speed: float | None = Field(None, alias="averageSpeed")
    max_speed: float | None = Field(None, alias="maxSpeed")
    average_heart_rate: float | None = Field(None, alias="averageHR")
    max_heart_rate: float | None = Field(None, alias="maxHR")
    calories: float | None = None

    def is_indoor(self, sport: str) -> bool:
        return self.type is not None and self.type.key in SPORTS[sport].indoor

    def to_parsed(self, sport: str) -> ParsedActivity | None:
        """The activity without its recording, for when there is no file to read."""
        duration = self.elapsed or self.duration
        if not self.start or not duration:
            return None
        moving_time = self.moving or self.duration or duration
        return ParsedActivity(
            started_at=self.start.replace(tzinfo=UTC),
            local_start=self.local_start and self.local_start.replace(tzinfo=None),
            duration=round(duration),
            moving_time=round(moving_time),
            sport=sport,
            indoor=self.is_indoor(sport),
            distance=self.distance or None,
            ascent=self.ascent,
            average_speed=self.distance / moving_time if self.distance else None,
            max_speed=self.max_speed or None,
            average_heart_rate=round(self.average_heart_rate) if self.average_heart_rate else None,
            max_heart_rate=round(self.max_heart_rate) if self.max_heart_rate else None,
            calories=round(self.calories) if self.calories else None,
        )


class GarminClient:
    """Reads one user's data. Garmin gives out a token for the key, which lasts up to a day."""

    def __init__(self, http: httpx.AsyncClient, key: str) -> None:
        self.http = http
        self.key = key
        self.token: str | None = None
        self.next_request_at = 0.0

    async def log_in(self) -> None:
        response = await self._send("POST", TOKEN_PATH, {"Authorization": f"ApiKey {self.key}", "Accept": "*/*"})
        if response.status_code == 400:
            raise KeyRejected
        self._check(response)
        token = response.text.strip()
        try:
            # Only makes sure that it is a token. It goes straight back to Garmin, which is what checks it.
            jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError as error:
            logger.error("Garmin's answer to a key wasn't a token")
            raise GarminUnavailable from error
        self.token = token

    async def list_activities(
        self, sport: str, *, offset: int, limit: int, since: date | None = None
    ) -> list[GarminActivity]:
        """Newest first."""
        params: dict[str, Any] = {"start": offset, "limit": limit, "activityType": SPORTS[sport].garmin_type}
        if since:
            params["startDate"] = since.isoformat()
        response = await self._get(LIST_PATH, params)
        self._check(response)
        try:
            return [GarminActivity.model_validate(item) for item in response.json() or []]
        except (ValueError, ValidationError) as error:
            # Not the error itself, because it can include what is in the list.
            logger.error("Garmin's list of activities wasn't in the expected form: %s", type(error).__name__)
            raise GarminUnavailable from None

    async def download(self, activity_id: int) -> bytes | None:
        """A ZIP with the original file in it. Nothing if the activity has no file, such as one typed into Connect."""
        response = await self._get(f"{FILE_PATH}/{activity_id}")
        if response.status_code in (400, 404):
            return None
        self._check(response)
        return response.content or None

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        if self.token is None:
            await self.log_in()
        response = await self._send("GET", path, {"Authorization": f"Bearer {self.token}"}, params)
        if response.status_code == 401:
            # The token can stop working early.
            await self.log_in()
            response = await self._send("GET", path, {"Authorization": f"Bearer {self.token}"}, params)
        return response

    async def _send(
        self, method: str, path: str, headers: dict[str, str], params: dict[str, Any] | None = None
    ) -> httpx.Response:
        for pause in (*SECONDS_BEFORE_RETRIES, None):
            await asyncio.sleep(self.next_request_at - time.monotonic())
            self.next_request_at = time.monotonic() + SECONDS_BETWEEN_REQUESTS
            try:
                response = await self.http.request(method, path, headers=headers, params=params)
            except httpx.TransportError as error:
                logger.warning("Couldn't reach Garmin: %s", type(error).__name__)
            else:
                if response.status_code == 429:
                    raise RateLimited(read_pause(response.headers.get("Retry-After")))
                if response.status_code < 500:
                    return response
                logger.warning("Garmin answered %s with %d", path, response.status_code)
            if pause is not None:
                await asyncio.sleep(pause)
        raise GarminUnavailable

    def _check(self, response: httpx.Response) -> None:
        # A web page is from something in front of Garmin, such as its protection from attacks, and isn't about the key.
        is_page = "html" in response.headers.get("Content-Type", "")
        if response.status_code == 401 or (response.status_code == 403 and not is_page):
            raise KeyRejected
        if not response.is_success:
            logger.error("Garmin answered %s with %d", response.request.url.path, response.status_code)
            raise GarminUnavailable


def read_pause(header: str | None) -> int:
    """How long to wait. The header can also be a date, which is treated like a missing one."""
    seconds = int(header) if header and header.isascii() and header.isdigit() else DEFAULT_PAUSE
    return min(max(seconds, 60), LONGEST_PAUSE)
