"""Every read and write of planned routes goes through here. Each function only touches the given user's routes."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.path import build_thumbnail
from app.routes.models import Route
from app.routes.planner import Planner
from app.routes.schemas import NewRoute
from app.users.models import User


class RouteNotFound(Exception):
    pass


async def get_routes(session: AsyncSession, user: User) -> list[Route]:
    """The last changed one first."""
    return list(await session.scalars(select(Route).where(Route.user_id == user.id).order_by(Route.updated_at.desc())))


async def get_all_routes(session: AsyncSession, user: User) -> list[Route]:
    """With the whole way, for the export."""
    query = select(Route).where(Route.user_id == user.id).order_by(Route.created_at).options(undefer(Route.legs))
    return list(await session.scalars(query))


async def get_route(session: AsyncSession, user: User, route_id: uuid.UUID) -> Route:
    query = select(Route).where(Route.user_id == user.id, Route.id == route_id).options(undefer(Route.legs))
    route = await session.scalar(query)
    if route is None:
        raise RouteNotFound
    return route


async def save_route(session: AsyncSession, user: User, planner: Planner, route: Route | None, new: NewRoute) -> Route:
    """Plans it again instead of taking the way from the browser. The planner usually remembers it."""
    plan = await planner.plan(new.sport, new.waypoints)
    if route is None:
        route = Route(user_id=user.id)
        session.add(route)
    route.sport = new.sport
    route.name = new.name
    route.waypoints = [waypoint.model_dump() for waypoint in new.waypoints]
    route.legs = plan.legs
    route.distance = plan.distance
    route.ascent = plan.ascent
    route.descent = plan.descent
    route.thumbnail = build_thumbnail([point[:2] for leg in plan.legs for point in leg])
    await session.commit()
    await session.refresh(route, ["updated_at"])
    return route


async def delete_route(session: AsyncSession, user: User, route_id: uuid.UUID) -> None:
    await session.delete(await get_route(session, user, route_id))
    await session.commit()
