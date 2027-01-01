"""Requests to the free services that find routes and places. Volunteers run both, so this is careful with them."""

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# They ask apps to say what they are. It has nothing about who runs this one or who is using it.
HEADERS = {"User-Agent": "self-hosted-fitness-app", "X-Client-Id": "self-hosted-fitness-app"}
TIMEOUT = 20


class ServiceUnavailable(Exception):
    """The message is shown to the user."""


class Service:
    def __init__(self, url: str, name: str) -> None:
        self.url = url
        self.name = name
        # Set by the tests.
        self.transport: httpx.AsyncBaseTransport | None = None
        # One request at a time, for everyone who uses this app.
        self.turn = asyncio.Lock()

    async def get(self, path: str, params: dict[str, Any]) -> httpx.Response:
        """The answer, which can be that there is something wrong with the request."""
        unavailable = ServiceUnavailable(f"{self.name} isn't answering at the moment. Try again shortly.")
        async with (
            self.turn,
            httpx.AsyncClient(base_url=self.url, headers=HEADERS, timeout=TIMEOUT, transport=self.transport) as http,
        ):
            try:
                response = await http.get(path, params=params)
            except httpx.TransportError as error:
                logger.warning("%s can't be reached: %s", self.name, type(error).__name__)
                raise unavailable from None
        if response.status_code == 429:
            raise ServiceUnavailable(f"{self.name} is busy. Try again in a minute.")
        if response.status_code >= 500 or response.is_redirect:
            logger.warning("%s answered with %d", self.name, response.status_code)
            raise unavailable
        return response
