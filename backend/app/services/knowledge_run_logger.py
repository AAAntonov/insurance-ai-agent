import uuid
from datetime import UTC, datetime

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_knowledge_run(
    *,
    run_id: str,
    user_id: str,
    task_id: str,
    started_at: str,
    finished_at: str,
    duration_ms: int,
    recommended_action: str,
    duplicate_count: int,
    target_knowledge_id: str | None,
    model_id: str,
    prompt_version: str,
    mock_mode: bool,
    status: str,
    error_type: str | None,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": "knowledge",
        "user_id": user_id,
        "task_id": task_id,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "recommended_action": recommended_action,
        "duplicate_count": duplicate_count,
        "target_knowledge_id": target_knowledge_id,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "mock_mode": mock_mode,
        "status": status,
        "error_type": error_type,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    append_jsonl(get_logs_dir() / "agent_runs.jsonl", record)
