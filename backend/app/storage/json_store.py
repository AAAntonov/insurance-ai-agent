import json
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from app.storage.exceptions import ConcurrentWriteError, CorruptedJsonError

_WINDOWS_RETRY_ERRNOS = {5, 32, 33, 1224}


def _retryable_os_error(exc: OSError) -> bool:
    return exc.errno in _WINDOWS_RETRY_ERRNOS or getattr(exc, "winerror", None) in _WINDOWS_RETRY_ERRNOS


def _sleep_backoff(attempt: int) -> None:
    time.sleep(min(0.05 * (attempt + 1), 0.5))


def read_json(path: Path) -> list[Any] | dict[str, Any]:
    if not path.exists():
        return []
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        raise CorruptedJsonError(str(path), str(exc)) from exc


def backup_json(path: Path) -> Path | None:
    if not path.exists():
        return None
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_name(f"{path.stem}.{timestamp}.bak{path.suffix}")
    try:
        shutil.copy2(path, backup_path)
        return backup_path
    except OSError:
        return None


def _direct_write_json(path: Path, data: list[Any] | dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    last_err: OSError | None = None
    for attempt in range(12):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return
        except OSError as exc:
            last_err = exc
            if not _retryable_os_error(exc):
                raise
            _sleep_backoff(attempt)
    if last_err:
        raise last_err


def _commit_temp_file(temp_file: Path, path: Path) -> None:
    last_err: OSError | None = None
    for attempt in range(12):
        try:
            os.replace(str(temp_file), str(path))
            return
        except OSError as exc:
            last_err = exc
            if not _retryable_os_error(exc):
                break
            _sleep_backoff(attempt)

    backup_json(path)
    for attempt in range(12):
        try:
            shutil.copyfile(str(temp_file), str(path))
            temp_file.unlink(missing_ok=True)
            return
        except OSError as exc:
            last_err = exc
            if not _retryable_os_error(exc):
                break
            _sleep_backoff(attempt)

    data = json.loads(temp_file.read_text(encoding="utf-8"))
    temp_file.unlink(missing_ok=True)
    _direct_write_json(path, data)


def atomic_write_json(path: Path, data: list[Any] | dict[str, Any]) -> None:
    """Атомарная запись через temp-файл с retry/fallback для Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        suffix=".json.tmp",
        dir=str(path.parent),
        text=True,
    )
    temp_file = Path(temp_path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        _commit_temp_file(temp_file, path)
    except Exception:
        temp_file.unlink(missing_ok=True)
        raise
    else:
        temp_file.unlink(missing_ok=True)


def write_json(path: Path, data: list[Any] | dict[str, Any]) -> None:
    """Запись с резервной копией."""
    backup_json(path)
    atomic_write_json(path, data)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    last_err: OSError | None = None
    line = json.dumps(record, ensure_ascii=False) + "\n"
    for attempt in range(12):
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
            return
        except OSError as exc:
            last_err = exc
            if not _retryable_os_error(exc):
                raise
            _sleep_backoff(attempt)
    if last_err:
        raise last_err


@contextmanager
def file_lock(path: Path, *, timeout: float = 5.0) -> Iterator[None]:
    lock_path = path.with_suffix(path.suffix + ".lock")
    start = time.monotonic()
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            if time.monotonic() - start > timeout:
                raise ConcurrentWriteError(str(path))
            time.sleep(0.05)
    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)
