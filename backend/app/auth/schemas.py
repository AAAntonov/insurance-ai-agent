from pydantic import BaseModel, EmailStr, Field

from app.auth.models import UserRole


class User(BaseModel):
    id: str
    name: str
    email: EmailStr
    role: UserRole
    insurance_types: list[str] = Field(default_factory=list)
    active: bool = True


class UserPublic(BaseModel):
    """Пользователь для списка входа (без лишних полей)."""

    id: str
    name: str
    email: EmailStr
    role: UserRole
    insurance_types: list[str]


class LoginRequest(BaseModel):
    user_id: str


class LoginResponse(BaseModel):
    session_token: str
    user: UserPublic


class LogoutResponse(BaseModel):
    message: str
