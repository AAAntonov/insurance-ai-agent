from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.paths import get_project_root
from app.dashboard.schemas import DashboardBundle, DashboardFilter
from app.storage.json_store import atomic_write_json, backup_json, file_lock


CACHE_SCHEMA_VERSION = "1.0"


def get_cache_dir() -> Path:
    path = get_project_root() / "cache" / "dashboard"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _filter_key(filters: DashboardFilter, role_scope: str, user_id: str) -> str:
    payload = {
        "filters": filters.model_dump(mode="json"),
        "role_scope": role_scope,
        "user_id": user_id,
        "schema_version": CACHE_SCHEMA_VERSION,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def cache_path(key: str) -> Path:
    return get_cache_dir() / f"{key}.json"


def read_cache(key: str, source_mtimes: dict[str, float]) -> DashboardBundle | None:
    path = cache_path(key)
    if not path.exists():
        return None
    try:
        with file_lock(path):
            data = json.loads(path.read_text(encoding="utf-8"))
        cached_mtimes = data.get("source_mtimes") or {}
        if cached_mtimes != source_mtimes:
            return None
        bundle = DashboardBundle.model_validate(data["bundle"])
        bundle.meta.cache_hit = True
        return bundle
    except Exception:
        return None


def write_cache(key: str, bundle: DashboardBundle, source_mtimes: dict[str, float]) -> None:
    path = cache_path(key)
    payload = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "filter_key": key,
        "source_mtimes": source_mtimes,
        "bundle": bundle.model_dump(mode="json"),
    }
    with file_lock(path):
        backup_json(path)
        atomic_write_json(path, payload)


def cache_status() -> dict[str, Any]:
    cache_dir = get_cache_dir()
    files = sorted(cache_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return {"exists": False}
    latest = files[0]
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
        return {
            "exists": True,
            "generated_at": data.get("generated_at"),
            "schema_version": data.get("schema_version"),
            "filter_key": data.get("filter_key"),
            "source_mtimes": data.get("source_mtimes") or {},
        }
    except Exception:
        return {"exists": False}
