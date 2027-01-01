from typing import Annotated

from fastapi import Depends

from app.auth import LoginDep
from app.db import SessionDep
from app.users.models import User
from app.users.service import get_or_create_user


async def current_user(login: LoginDep, session: SessionDep) -> User:
    return await get_or_create_user(session, login.email)


UserDep = Annotated[User, Depends(current_user)]
