from datetime import UTC, datetime
from typing import Any

from app.core.paths import get_logs_dir
from app.storage.json_store import append_jsonl


def log_retrieval_run(
    *,
    run_id: str,
    user_id: str,
    question_id: str | None,
    insurance_type: str,
    started_at: str,
    finished_at: str,
    duration_ms: int,
    search_mode: str,
    filters_summary: dict[str, Any],
    returned_count: int,
    source_ids: list[str],
    status: str,
    error_type: str | None,
    mock_mode: bool,
    index_version: str | None,
) -> None:
    record = {
        "run_id": run_id,
        "agent_id": "retrieval",
        "user_id": user_id,
        "question_id": question_id,
        "insurance_type": insurance_type,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_ms": duration_ms,
        "search_mode": search_mode,
        "filters_summary": filters_summary,
        "returned_count": returned_count,
        "source_ids": source_ids,
        "status": status,
        "error_type": error_type,
        "mock_mode": mock_mode,
        "index_version": index_version,
        "logged_at": datetime.now(UTC).isoformat(),
    }
    append_jsonl(get_logs_dir() / "agent_runs.jsonl", record)
