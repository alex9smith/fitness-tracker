import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from starlette.concurrency import run_in_threadpool

from app.db import SessionDep
from app.outside import ServiceUnavailable
from app.routes import service
from app.routes.gpx import build_gpx
from app.routes.planner import NoWay, Planner
from app.routes.schemas import NewRoute, Plan, RouteDetails, RouteRequest, RouteSummary
from app.users.dependencies import UserDep

router = APIRouter(prefix="/routes", tags=["routes"])


def get_planner(request: Request) -> Planner:
    return request.app.state.planner


PlannerDep = Annotated[Planner, Depends(get_planner)]


@asynccontextmanager
async def explain_problems() -> AsyncIterator[None]:
    try:
        yield
    except NoWay as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    except ServiceUnavailable as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.get("")
async def get_routes(session: SessionDep, user: UserDep) -> list[RouteSummary]:
    """The last changed one first."""
    return [RouteSummary.model_validate(route) for route in await service.get_routes(session, user)]


@router.post("/plan")
async def plan(wanted: RouteRequest, planner: PlannerDep) -> Plan:
    """Finds the way between the waypoints, without saving it."""
    async with explain_problems():
        return await planner.plan(wanted.sport, wanted.waypoints)


@router.post("", status_code=status.HTTP_201_CREATED)
async def add(new: NewRoute, planner: PlannerDep, session: SessionDep, user: UserDep) -> RouteDetails:
    async with explain_problems():
        return RouteDetails.model_validate(await service.save_route(session, user, planner, None, new))


@router.get("/{route_id}")
async def get(route_id: uuid.UUID, planner: PlannerDep, session: SessionDep, user: UserDep) -> RouteDetails:
    route = RouteDetails.model_validate(await service.get_route(session, user, route_id))
    planner.remember_route(route.sport, route.waypoints, route.legs)
    return route


@router.put("/{route_id}")
async def change(
    route_id: uuid.UUID, new: NewRoute, planner: PlannerDep, session: SessionDep, user: UserDep
) -> RouteDetails:
    route = await service.get_route(session, user, route_id)
    async with explain_problems():
        return RouteDetails.model_validate(await service.save_route(session, user, planner, route, new))


@router.delete("/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(route_id: uuid.UUID, session: SessionDep, user: UserDep) -> None:
    await service.delete_route(session, user, route_id)


@router.get("/{route_id}/gpx")
async def get_gpx(route_id: uuid.UUID, session: SessionDep, user: UserDep) -> Response:
    """The route as a file for a bike computer, a watch or another app."""
    route = await service.get_route(session, user, route_id)
    content = await run_in_threadpool(build_gpx, route.name, route.legs)
    name = re.sub(r"[^\w \-]", "", route.name).strip() or "route"
    headers = {"Content-Disposition": f"attachment; filename=\"route.gpx\"; filename*=UTF-8''{quote(name)}.gpx"}
    return Response(content, media_type="application/gpx+xml", headers=headers)
