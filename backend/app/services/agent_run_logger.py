from datetime import UTC, datetime
from typing import Any

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_agent_run(
    *,
    run_id: str,
    agent_id: str,
    user_id: str,
    started_at: str,
    finished_at: str,
    duration_ms: int,
    input_summary: dict[str, Any],
    output: dict[str, Any] | None,
    model_id: str,
    prompt_version: str,
    status: str,
    error_type: str | None,
    mock_mode: bool,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": agent_id,
        "user_id": user_id,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "input_summary": input_summary,
        "output": output,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "status": status,
        "error_type": error_type,
        "mock_mode": mock_mode,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    path = get_logs_dir() / "agent_runs.jsonl"
    append_jsonl(path, record)
