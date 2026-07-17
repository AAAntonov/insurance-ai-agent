import secrets
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

_sessions: dict[str, str] = {}


def create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    _sessions[token] = user_id
    return token


def get_user_id_by_token(token: str) -> str | None:
    return _sessions.get(token)


def delete_session(token: str) -> None:
    _sessions.pop(token, None)


def clear_all_sessions() -> None:
    _sessions.clear()
