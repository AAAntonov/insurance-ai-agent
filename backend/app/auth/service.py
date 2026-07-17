from pathlib import Path

from pydantic import ValidationError

from app.auth.models import UserRole
from app.auth.schemas import User, UserPublic
from app.core.config.loader import get_config
from app.core.paths import get_data_dir
from app.storage.json_store import read_json


class UserNotFoundError(Exception):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id
        super().__init__(f"Пользователь не найден: {user_id}")


class UserInactiveError(Exception):
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id
        super().__init__(f"Пользователь неактивен: {user_id}")


def _users_file() -> Path:
    return get_data_dir() / "users.json"


def _parse_users(raw: list | dict) -> list[User]:
    if not isinstance(raw, list):
        return []
    users: list[User] = []
    for item in raw:
        try:
            users.append(User.model_validate(item))
        except ValidationError:
            continue
    return users


def load_users() -> list[User]:
    raw = read_json(_users_file())
    if not isinstance(raw, list):
        return []
    return _parse_users(raw)


def get_user_by_id(user_id: str) -> User | None:
    for user in load_users():
        if user.id == user_id:
            return user
    return None


def get_active_users() -> list[UserPublic]:
    return [
        UserPublic(
            id=u.id,
            name=u.name,
            email=u.email,
            role=u.role,
            insurance_types=u.insurance_types,
        )
        for u in load_users()
        if u.active
    ]


def authenticate(user_id: str) -> User:
    user = get_user_by_id(user_id)
    if user is None:
        raise UserNotFoundError(user_id)
    if not user.active:
        raise UserInactiveError(user_id)
    return user


def user_has_insurance_access(user: User, insurance_type: str) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    return insurance_type in user.insurance_types


def get_valid_insurance_type_ids() -> set[str]:
    config = get_config()
    return config.get_insurance_type_ids()
