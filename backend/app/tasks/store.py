import json
import uuid
from typing import Any

from app.core.paths import get_data_dir
from app.storage.exceptions import CorruptedJsonError
from app.storage.json_store import backup_json, file_lock, read_json
from app.tasks.models import Task


def _tasks_path():
    return get_data_dir() / "tasks.json"


def load_tasks() -> list[Task]:
    raw = read_json(_tasks_path())
    if not isinstance(raw, list):
        raise CorruptedJsonError(str(_tasks_path()), "ожидался массив")
    return [Task.model_validate(item) for item in raw]


def _write_tasks_locked(tasks: list[Task]) -> None:
    path = _tasks_path()
    backup_json(path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([t.model_dump(mode="json") for t in tasks], f, ensure_ascii=False, indent=2)


def save_tasks(tasks: list[Task]) -> None:
    with file_lock(_tasks_path()):
        _write_tasks_locked(tasks)


def mutate_tasks(mutator) -> Any:
    """Атомарное чтение-модификация-запись с блокировкой."""
    path = _tasks_path()
    with file_lock(path):
        tasks = load_tasks()
        result = mutator(tasks)
        _write_tasks_locked(tasks)
        return result


def create_task_id() -> str:
    return f"task_{uuid.uuid4().hex[:12]}"
