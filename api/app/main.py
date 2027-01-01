import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import frontend
from app.auth import build_authenticator, check_origin
from app.config import Settings, get_settings
from app.db import SessionDep, build_engine, build_sessionmaker
from app.logging import configure_logging
from app.users.dependencies import current_user
from app.users.router import router as users_router

logger = logging.getLogger(__name__)


async def health(session: SessionDep) -> dict[str, str]:
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.error("The database isn't answering: %s", error)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Database unavailable") from error
    return {"status": "ok"}


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_logging()
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(
        title="Cycling tracker",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.sessionmaker = build_sessionmaker(engine)
    app.state.cors_origins = settings.cors_origin_list
    app.state.authenticator = build_authenticator(settings)

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Accept", "Content-Type", "X-Requested-With"],
        )

    app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)

    # Every API route needs a user. Routes also ask for it themselves, to find that user's own data.
    api = APIRouter(prefix="/api/v1", dependencies=[Depends(check_origin), Depends(current_user)])
    api.include_router(users_router)
    app.include_router(api)

    if settings.frontend_dir:
        app.include_router(frontend.build_router(settings))
    return app
