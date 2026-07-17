from datetime import UTC, datetime

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_answer_run(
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
    input_source_ids: list[str],
    used_source_ids: list[str],
    status: str,
    unsupported_claims_count: int,
    needs_methodologist: bool,
    error_type: str | None,
    mock_mode: bool,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": "answer",
        "user_id": user_id,
        "question_id": question_id,
        "insurance_type": insurance_type,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "input_source_ids": input_source_ids,
        "used_source_ids": used_source_ids,
        "status": status,
        "unsupported_claims_count": unsupported_claims_count,
        "needs_methodologist": needs_methodologist,
        "error_type": error_type,
        "mock_mode": mock_mode,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    append_jsonl(get_logs_dir() / "agent_runs.jsonl", record)
