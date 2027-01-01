from fastapi import APIRouter

from app.db import SessionDep
from app.users import service
from app.users.dependencies import UserDep
from app.users.schemas import UserChanges, UserResponse

router = APIRouter(prefix="/me", tags=["users"])


@router.get("")
async def get(user: UserDep) -> UserResponse:
    return UserResponse.model_validate(user)


@router.patch("")
async def change(changes: UserChanges, session: SessionDep, user: UserDep) -> UserResponse:
    return UserResponse.model_validate(await service.change_user(session, user, changes))
