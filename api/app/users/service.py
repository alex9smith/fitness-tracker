from datetime import UTC, date, datetime, tzinfo
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import User
from app.users.schemas import UserChanges


async def get_or_create_user(session: AsyncSession, email: str) -> User:
    """Anyone the login lets in gets an account on their first visit."""
    find = select(User).where(User.email == email)
    user = await session.scalar(find)
    if user is None:
        # A page's first requests arrive together, so another one may create the user at the same moment.
        await session.execute(insert(User).values(email=email).on_conflict_do_nothing())
        await session.commit()
        user = (await session.scalars(find)).one()
    return user


async def change_user(session: AsyncSession, user: User, changes: UserChanges) -> User:
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(user, name, value)
    await session.commit()
    return user


def timezone_of(user: User) -> tzinfo:
    return ZoneInfo(user.timezone) if user.timezone else UTC


def today(user: User) -> date:
    """The user's date, whatever timezone the server is in."""
    return datetime.now(timezone_of(user)).date()
