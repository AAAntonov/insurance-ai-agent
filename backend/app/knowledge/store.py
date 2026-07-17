import json
import re
import uuid
from typing import Any

from app.core.paths import get_data_dir
from app.knowledge.models import Knowledge
from app.storage.exceptions import CorruptedJsonError
from app.storage.json_store import backup_json, file_lock, read_json


def _path():
    return get_data_dir() / "knowledge.json"


def load_knowledge_items() -> list[Knowledge]:
    raw = read_json(_path())
    if not isinstance(raw, list):
        raise CorruptedJsonError(str(_path()), "ожидался массив")
    items: list[Knowledge] = []
    for item in raw:
        normalized = _normalize_legacy(item)
        items.append(Knowledge.model_validate(normalized))
    return items


def _normalize_legacy(item: dict[str, Any]) -> dict[str, Any]:
    data = dict(item)
    if "short_summary" not in data and "text" in data:
        data["short_summary"] = data["text"][:200]
    if "knowledge_type" not in data:
        data["knowledge_type"] = "expert_explanation"
    if data.get("status") == "active" and "approved_at" not in data:
        data.setdefault("approved_at", data.get("updated_at"))
    return data


def _write_locked(items: list[Knowledge]) -> None:
    path = _path()
    backup_json(path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([k.model_dump(mode="json") for k in items], f, ensure_ascii=False, indent=2)


def save_knowledge_items(items: list[Knowledge]) -> None:
    with file_lock(_path()):
        _write_locked(items)


def mutate_knowledge(mutator):
    with file_lock(_path()):
        items = load_knowledge_items()
        result = mutator(items)
        _write_locked(items)
        return result


def create_knowledge_id() -> str:
    return f"know_{uuid.uuid4().hex[:12]}"


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[\w\u0400-\u04FF]+", text.lower())
    return {w for w in words if len(w) > 2}


def keyword_similarity(a: str, b: str) -> float:
    ta, tb = tokenize(a), tokenize(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
