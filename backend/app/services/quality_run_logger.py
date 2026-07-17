from datetime import UTC, datetime
from typing import Any

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_quality_run(
    *,
    run_id: str,
    user_id: str,
    question_id: str | None,
    started_at: str,
    finished_at: str,
    duration_ms: int,
    decision: str,
    quality_status: str,
    retry_target: str | None,
    needs_methodologist: bool,
    methodologist_group: str | None,
    failed_checks: list[str],
    warning_checks: list[str],
    attempt_counters: dict[str, Any],
    model_id: str,
    prompt_version: str,
    mock_mode: bool,
    error_type: str | None,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": "quality",
        "user_id": user_id,
        "question_id": question_id,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "decision": decision,
        "quality_status": quality_status,
        "retry_target": retry_target,
        "needs_methodologist": needs_methodologist,
        "methodologist_group": methodologist_group,
        "failed_checks": failed_checks,
        "warning_checks": warning_checks,
        "attempt_counters": attempt_counters,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "mock_mode": mock_mode,
        "error_type": error_type,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    append_jsonl(get_logs_dir() / "agent_runs.jsonl", record)
