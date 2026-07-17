import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import yaml

from app.core.paths import get_graphs_dir, get_project_root
from app.graph.models import GraphConfig


def _direct_write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(
            data,
            f,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )


def atomic_write_yaml(path: Path, data: dict) -> None:
    """Атомарная запись YAML через временный файл с fallback (Windows/Cyrillic)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        suffix=".yaml.tmp",
        dir=str(path.parent),
        text=True,
    )
    temp_file = Path(temp_path)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.dump(
                data,
                f,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            )
        try:
            os.replace(str(temp_file), str(path))
        except OSError:
            backup_file(path)
            _direct_write_yaml(path, data)
            temp_file.unlink(missing_ok=True)
    except Exception:
        temp_file.unlink(missing_ok=True)
        raise


def backup_file(path: Path) -> Path | None:
    if not path.exists():
        return None
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_suffix(f".{timestamp}.bak.yaml")
    backup_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return backup_path


def load_yaml_graph(path: Path) -> GraphConfig:
    if not path.exists():
        raise FileNotFoundError(f"Graph file not found: {path}")
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return GraphConfig.model_validate(data)


def save_graph_config(path: Path, graph: GraphConfig) -> None:
    graph_dict = graph.model_dump(mode="json")
    atomic_write_yaml(path, graph_dict)


def get_active_graph_path() -> Path:
    return get_graphs_dir() / "active_graph.yaml"


def get_versions_dir() -> Path:
    versions = get_graphs_dir() / "versions"
    versions.mkdir(parents=True, exist_ok=True)
    return versions
