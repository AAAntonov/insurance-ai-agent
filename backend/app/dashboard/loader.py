from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.paths import get_data_dir, get_logs_dir, get_project_root
from app.runtime.paths import get_events_dir, get_runs_dir
from app.storage.json_store import read_json


@dataclass
class LoadedDashboardData:
    questions: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    feedback: list[dict[str, Any]] = field(default_factory=list)
    knowledge: list[dict[str, Any]] = field(default_factory=list)
    documents: list[dict[str, Any]] = field(default_factory=list)
    runtime_runs: list[dict[str, Any]] = field(default_factory=list)
    runtime_events: list[dict[str, Any]] = field(default_factory=list)
    agent_runs: list[dict[str, Any]] = field(default_factory=list)
    user_actions: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    source_mtimes: dict[str, float] = field(default_factory=dict)


def _safe_list(path: Path, source_name: str, warnings: list[dict[str, Any]]) -> list[Any]:
    if not path.exists():
        return []
    try:
        data = read_json(path)
        if isinstance(data, list):
            return data
        warnings.append({"source": source_name, "skipped_count": 1, "message": "Expected list root"})
        return []
    except Exception as exc:
        warnings.append({"source": source_name, "skipped_count": 1, "message": str(exc)})
        return []


def _safe_record(path: Path, source_name: str, warnings: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = read_json(path)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        warnings.append({"source": source_name, "skipped_count": 1, "message": str(exc)})
        return None


def _load_jsonl(path: Path, source_name: str, warnings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    skipped = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                records.append(item)
            else:
                skipped += 1
        except json.JSONDecodeError:
            skipped += 1
    if skipped:
        warnings.append({"source": source_name, "skipped_count": skipped, "message": "Invalid JSONL lines"})
    return records


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def load_dashboard_data() -> LoadedDashboardData:
    warnings: list[dict[str, Any]] = []
    data_dir = get_data_dir()
    logs_dir = get_logs_dir()
    runs_dir = get_runs_dir()
    events_dir = get_events_dir()
    cache_dir = get_project_root() / "cache" / "dashboard"

    sources = {
        "questions": data_dir / "questions.json",
        "tasks": data_dir / "tasks.json",
        "feedback": data_dir / "feedback.json",
        "knowledge": data_dir / "knowledge.json",
        "documents": data_dir / "documents.json",
        "agent_runs": logs_dir / "agent_runs.jsonl",
        "user_actions": logs_dir / "user_actions.jsonl",
    }

    mtimes = {name: _mtime(path) for name, path in sources.items()}
    mtimes["runtime_runs"] = _mtime(runs_dir)
    mtimes["runtime_events"] = _mtime(events_dir)
    mtimes["dashboard_cache"] = _mtime(cache_dir)

    runtime_runs: list[dict[str, Any]] = []
    if runs_dir.exists():
        for path in runs_dir.glob("*.json"):
            if path.name.startswith("_"):
                continue
            record = _safe_record(path, f"runtime_run:{path.name}", warnings)
            if record:
                runtime_runs.append(record)

    runtime_events: list[dict[str, Any]] = []
    if events_dir.exists():
        for path in events_dir.glob("*.jsonl"):
            runtime_events.extend(_load_jsonl(path, f"runtime_events:{path.name}", warnings))

    return LoadedDashboardData(
        questions=_safe_list(sources["questions"], "questions.json", warnings),
        tasks=_safe_list(sources["tasks"], "tasks.json", warnings),
        feedback=_safe_list(sources["feedback"], "feedback.json", warnings),
        knowledge=_safe_list(sources["knowledge"], "knowledge.json", warnings),
        documents=_safe_list(sources["documents"], "documents.json", warnings),
        runtime_runs=runtime_runs,
        runtime_events=runtime_events,
        agent_runs=_load_jsonl(sources["agent_runs"], "agent_runs.jsonl", warnings),
        user_actions=_load_jsonl(sources["user_actions"], "user_actions.jsonl", warnings),
        warnings=warnings,
        source_mtimes=mtimes,
    )
