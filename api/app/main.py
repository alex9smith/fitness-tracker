import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import frontend
from app.activities.router import router as activities_router
from app.activities.service import ActivityNotFound
from app.auth import build_authenticator, check_origin
from app.config import Settings, get_settings
from app.db import SessionDep, build_engine, build_sessionmaker
from app.equipment.router import router as equipment_router
from app.equipment.service import EquipmentNotFound
from app.export.router import router as export_router
from app.garmin.keys import KeyBox
from app.garmin.router import router as garmin_router
from app.garmin.sync import Synchroniser
from app.goals.router import router as goals_router
from app.logging import configure_logging
from app.outside import Service
from app.places.router import router as places_router
from app.protection import Protection
from app.routes.planner import Planner
from app.routes.router import router as routes_router
from app.routes.service import RouteNotFound
from app.stats.router import router as stats_router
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


async def not_found(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Not Found"}, status.HTTP_404_NOT_FOUND)


async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """FastAPI's own answer repeats what was sent, which can be a Garmin key."""
    problems = [{name: problem[name] for name in ("type", "loc", "msg")} for problem in error.errors()]
    return JSONResponse({"detail": problems}, status.HTTP_422_UNPROCESSABLE_CONTENT)


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_logging()
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)

    async def config() -> dict[str, str]:
        """Settings that the frontend needs."""
        return {"map_style_url": settings.map_style_url}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        sync = asyncio.create_task(app.state.garmin.run_forever())
        yield
        sync.cancel()
        await asyncio.wait([sync])
        await engine.dispose()

    app = FastAPI(
        title="Fitness tracker",
        lifespan=lifespan,
        # The docs page runs scripts from another website, which could act as the user who opens it.
        docs_url="/api/docs" if settings.dev_user_email else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.dev_user_email else None,
    )
    app.state.sessionmaker = build_sessionmaker(engine)
    app.state.garmin = Synchroniser(
        app.state.sessionmaker,
        KeyBox(settings.secret_key),
        timedelta(minutes=settings.sync_interval_minutes),
        settings.garmin_api_url,
    )
    app.state.photon = Service(settings.places_url, "The address search")
    app.state.planner = Planner(Service(settings.routing_url, "The route planner"))
    app.state.cors_origins = settings.cors_origin_list
    app.state.authenticator = build_authenticator(settings)

    app.add_middleware(Protection)
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Accept", "Content-Type", "X-Requested-With"],
        )

    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(ActivityNotFound, not_found)
    app.add_exception_handler(EquipmentNotFound, not_found)
    app.add_exception_handler(RouteNotFound, not_found)
    app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)

    # Every API route needs a user. Routes also ask for it themselves, to find that user's own data.
    api = APIRouter(prefix="/api/v1", dependencies=[Depends(check_origin), Depends(current_user)])
    api.add_api_route("/config", config, methods=["GET"])
    api.include_router(users_router)
    api.include_router(activities_router)
    api.include_router(goals_router)
    api.include_router(stats_router)
    api.include_router(equipment_router)
    api.include_router(export_router)
    api.include_router(places_router)
    api.include_router(routes_router)
    api.include_router(garmin_router)
    app.include_router(api)

    if settings.frontend_dir:
        app.include_router(frontend.build_router(settings))
    return app
