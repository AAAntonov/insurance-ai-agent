from datetime import UTC, datetime

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_citation_run(
    *,
    run_id: str,
    user_id: str,
    question_id: str | None,
    insurance_type: str,
    started_at: str,
    finished_at: str,
    duration_ms: int,
    model_id: str,
    prompt_version: str,
    validation_status: str,
    verified_count: int,
    partial_count: int,
    invalid_count: int,
    needs_methodologist: bool,
    error_type: str | None,
    mock_mode: bool,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": "citation",
        "user_id": user_id,
        "question_id": question_id,
        "insurance_type": insurance_type,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "validation_status": validation_status,
        "verified_count": verified_count,
        "partial_count": partial_count,
        "invalid_count": invalid_count,
        "needs_methodologist": needs_methodologist,
        "error_type": error_type,
        "mock_mode": mock_mode,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    append_jsonl(get_logs_dir() / "agent_runs.jsonl", record)
