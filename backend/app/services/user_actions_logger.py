import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_user_action(
    *,
    user_id: str,
    user_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    previous_state: dict[str, Any] | None = None,
    new_state: dict[str, Any] | None = None,
    comment: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    record = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(UTC).isoformat(),
        "user_id": user_id,
        "user_role": user_role,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "previous_state": _safe_state(previous_state),
        "new_state": _safe_state(new_state),
        "comment": comment,
        "metadata": metadata or {},
    }
    append_jsonl(get_logs_dir() / "user_actions.jsonl", record)


def _safe_state(state: dict[str, Any] | None) -> dict[str, Any]:
    if not state:
        return {}
    safe: dict[str, Any] = {}
    for key, value in state.items():
        if key in ("answer", "ai_answer", "question") and isinstance(value, str):
            safe[key] = value[:200] + ("..." if len(value) > 200 else "")
        elif key in ("methodologist_answer", "comments"):
            safe[key] = "[redacted]"
        else:
            safe[key] = value
    return safe
