from typing import Annotated, Callable

from fastapi import Depends, Header, HTTPException, status

from app.auth.models import UserRole
from app.auth.schemas import User
from app.auth.service import get_user_by_id
from app.auth.session import get_user_id_by_token

SESSION_HEADER = "X-Session-Token"


async def get_session_token(
    x_session_token: Annotated[str | None, Header(alias=SESSION_HEADER)] = None,
) -> str:
    if not x_session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется заголовок X-Session-Token",
        )
    return x_session_token


async def get_current_user(token: str = Depends(get_session_token)) -> User:
    user_id = get_user_id_by_token(token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна или истекла",
        )
    user = get_user_by_id(user_id)
    if user is None or not user.active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь недоступен",
        )
    return user


def require_role(role: UserRole) -> Callable:
    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role == UserRole.ADMIN:
            return current_user
        if current_user.role != role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Доступ запрещён. Требуется роль: {role.value}",
            )
        return current_user

    return checker


def require_any_role(*roles: UserRole) -> Callable:
    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role == UserRole.ADMIN:
            return current_user
        if current_user.role not in roles:
            allowed = ", ".join(r.value for r in roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Доступ запрещён. Требуется одна из ролей: {allowed}",
            )
        return current_user

    return checker
