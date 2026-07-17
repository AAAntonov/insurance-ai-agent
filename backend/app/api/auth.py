from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import (
    get_current_user,
    require_any_role,
    require_role,
)
from app.auth.models import UserRole
from app.auth.schemas import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    User,
    UserPublic,
)
from app.auth.service import UserInactiveError, UserNotFoundError, authenticate, get_active_users
from app.auth.session import create_session, delete_session
from app.auth.dependencies import get_session_token

router = APIRouter(prefix="/auth")


@router.get("/users", response_model=list[UserPublic])
def list_users() -> list[UserPublic]:
    return get_active_users()


@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    try:
        user = authenticate(request.user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except UserInactiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    token = create_session(user.id)
    return LoginResponse(
        session_token=token,
        user=UserPublic(
            id=user.id,
            name=user.name,
            email=user.email,
            role=user.role,
            insurance_types=user.insurance_types,
        ),
    )


@router.get("/me", response_model=UserPublic)
def get_me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        role=current_user.role,
        insurance_types=current_user.insurance_types,
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(token: str = Depends(get_session_token)) -> LogoutResponse:
    delete_session(token)
    return LogoutResponse(message="Выход выполнен")


# --- Защищённые заглушки для проверки ролей (этап 3) ---

@router.get("/access/chat")
def access_chat(
    current_user: User = Depends(require_any_role(UserRole.EMPLOYEE)),
) -> dict:
    return {"section": "chat", "user_id": current_user.id}


@router.get("/access/tasks")
def access_tasks(
    current_user: User = Depends(require_any_role(UserRole.METHODOLOGIST)),
) -> dict:
    return {
        "section": "tasks",
        "user_id": current_user.id,
        "insurance_types": current_user.insurance_types,
    }


@router.get("/access/admin")
def access_admin(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> dict:
    return {"section": "admin", "user_id": current_user.id}
