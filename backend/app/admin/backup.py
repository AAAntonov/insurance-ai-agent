from __future__ import annotations

import io
import shutil
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from app.core.paths import get_data_dir, get_graphs_dir, get_project_root

BACKUP_ROOT = get_project_root() / "backups"
INCLUDE_DIRS = ("data", "config", "graphs", "prompts", "knowledge", "runtime", "cache")
EXCLUDE_NAMES = {".env", "node_modules", ".venv", "venv", "__pycache__"}


class BackupInfo(BaseModel):
    backup_id: str
    created_at: str
    size_bytes: int
    path: str


class BackupCreateResponse(BaseModel):
    backup_id: str
    created_at: str
    size_bytes: int
    message: str


def _now_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]


def _backup_path(backup_id: str) -> Path:
    return BACKUP_ROOT / f"{backup_id}.zip"


def list_backups() -> list[BackupInfo]:
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    items: list[BackupInfo] = []
    for path in sorted(BACKUP_ROOT.glob("*.zip"), reverse=True):
        stat = path.stat()
        items.append(
            BackupInfo(
                backup_id=path.stem,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC).isoformat(),
                size_bytes=stat.st_size,
                path=str(path),
            )
        )
    return items


def create_backup() -> BackupCreateResponse:
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    backup_id = _now_id()
    out_path = _backup_path(backup_id)
    root = get_project_root()

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for dir_name in INCLUDE_DIRS:
            src = root / dir_name
            if not src.exists():
                continue
            for file_path in src.rglob("*"):
                if not file_path.is_file():
                    continue
                if any(part in EXCLUDE_NAMES for part in file_path.parts):
                    continue
                if file_path.suffix == ".lock":
                    continue
                arcname = file_path.relative_to(root).as_posix()
                zf.write(file_path, arcname)

        docs_dir = root / "documents"
        if docs_dir.exists():
            for file_path in docs_dir.rglob("*"):
                if file_path.is_file():
                    zf.write(file_path, file_path.relative_to(root).as_posix())

    size = out_path.stat().st_size
    return BackupCreateResponse(
        backup_id=backup_id,
        created_at=datetime.now(UTC).isoformat(),
        size_bytes=size,
        message="Резервная копия создана",
    )


def restore_backup(backup_id: str, *, confirm: bool) -> dict:
    if not confirm:
        raise ValueError("Требуется confirm=true для восстановления")
    path = _backup_path(backup_id)
    if not path.exists():
        raise FileNotFoundError(f"Backup not found: {backup_id}")

    pre = create_backup()
    root = get_project_root()
    with zipfile.ZipFile(path, "r") as zf:
        for member in zf.namelist():
            if member.endswith("/"):
                continue
            if any(x in member.split("/") for x in EXCLUDE_NAMES):
                continue
            if member == ".env":
                continue
            target = root / member
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)

    return {
        "message": "Восстановление выполнено",
        "restored_from": backup_id,
        "pre_restore_backup_id": pre.backup_id,
    }
