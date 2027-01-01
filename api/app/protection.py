"""Limits and headers for every request, whether or not it has a login."""

from fastapi import HTTPException, status
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.imports.parsed import MAX_FILE_SIZE

MAX_BODY_SIZE = 1024 * 1024
# A little more than the file, for the rest of the form.
MAX_UPLOAD_SIZE = MAX_FILE_SIZE + 64 * 1024

# Map providers can keep their tiles anywhere, so any https address can be read from, but scripts only come from here.
CONTENT_POLICY = "; ".join(
    [
        "default-src 'self'",
        "connect-src 'self' https:",
        "img-src 'self' https: data: blob:",
        # The build puts small fonts inside the stylesheet.
        "font-src 'self' data:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)


class Protection:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Security-Policy"] = CONTENT_POLICY
                headers["X-Content-Type-Options"] = "nosniff"
                # Keeps activities out of the browser's cache, which outlasts the login.
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        # Uploads are read before the login is checked, so the limit can't depend on the login.
        limit = MAX_UPLOAD_SIZE if scope["path"].endswith("/upload") else MAX_BODY_SIZE
        length = Headers(scope=scope).get("Content-Length", "0")
        if not length.isdecimal() or int(length) > limit:
            response = JSONResponse({"detail": "That's too big."}, status.HTTP_413_CONTENT_TOO_LARGE)
            return await response(scope, receive, send_with_headers)

        size = 0

        async def receive_up_to_limit() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            # Not every request says how long it is.
            if size > limit:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "That's too big.")
            return message

        await self.app(scope, receive_up_to_limit, send_with_headers)
