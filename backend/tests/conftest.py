import shutil
from pathlib import Path

import pytest

from app.auth.session import clear_all_sessions
from app.core.config.loader import reset_config_cache
from app.core.paths import get_data_dir

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_FILES = ("questions.json", "tasks.json", "feedback.json", "knowledge.json", "documents.json")


@pytest.fixture(autouse=True)
def reset_global_state():
    clear_all_sessions()
    reset_config_cache()
    yield
    clear_all_sessions()
    reset_config_cache()


@pytest.fixture(autouse=True)
def restore_core_data_files(tmp_path: Path):
    """Восстанавливает основные JSON после каждого теста (изоляция от dashboard/runtime)."""
    backup_dir = tmp_path / "core_data_backup"
    backup_dir.mkdir()
    data_dir = get_data_dir()
    for name in DATA_FILES:
        src = data_dir / name
        if src.exists():
            shutil.copy(src, backup_dir / name)
    yield
    for name in DATA_FILES:
        bak = backup_dir / name
        if bak.exists():
            shutil.copy(bak, data_dir / name)


@pytest.fixture
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture
def valid_config_root(tmp_path: Path) -> Path:
    """Копия проекта с валидной конфигурацией во временной директории."""
    shutil.copytree(CONFIG_DIR, tmp_path / "config")
    (tmp_path / "data").mkdir()
    (tmp_path / "logs").mkdir()
    return tmp_path
