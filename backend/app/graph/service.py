from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

import yaml
from pydantic import ValidationError

from app.core.paths import get_project_root
from app.graph.models import (
    GraphConfig,
    GraphVersionDetail,
    GraphVersionInfo,
    SaveGraphResponse,
    ValidationResult,
)
from app.graph.storage import (
    atomic_write_yaml,
    backup_file,
    get_active_graph_path,
    get_versions_dir,
    load_yaml_graph,
    save_graph_config,
)
from app.graph.validator import validate_graph, validate_protected_nodes


class GraphServiceError(Exception):
    pass


class GraphValidationError(GraphServiceError):
    def __init__(self, result: ValidationResult) -> None:
        self.result = result
        super().__init__("Graph validation failed")


class GraphNotFoundError(GraphServiceError):
    pass


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _safe_version_filename(version_id: str) -> str:
    safe = re.sub(r"[^\w\-]", "_", version_id)
    return f"{safe}.yaml"


def get_active_graph() -> GraphConfig:
    return load_yaml_graph(get_active_graph_path())


def validate_graph_config(graph: GraphConfig) -> ValidationResult:
    return validate_graph(graph)


def save_active_graph(
    graph: GraphConfig,
    *,
    allow_warnings: bool = True,
) -> SaveGraphResponse:
    try:
        current = get_active_graph()
    except (FileNotFoundError, ValidationError):
        current = None

    if current is not None:
        protected_issues = validate_protected_nodes(current, graph)
        if protected_issues:
            result = ValidationResult(
                valid=False,
                errors=protected_issues,
                warnings=[],
            )
            raise GraphValidationError(result)

    result = validate_graph(graph)
    if not result.valid:
        raise GraphValidationError(result)

    graph.updated_at = _now_iso()
    path = get_active_graph_path()
    backup_file(path)
    save_graph_config(path, graph)

    return SaveGraphResponse(
        message="Граф успешно сохранён",
        graph=graph,
        warnings=result.warnings if allow_warnings else [],
    )


def create_version(graph: GraphConfig, created_by: str, description: str = "") -> GraphVersionInfo:
    version_id = f"{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    filename = _safe_version_filename(version_id)
    version_path = get_versions_dir() / filename

    version_data = {
        "version_id": version_id,
        "created_at": _now_iso(),
        "created_by": created_by,
        "description": description,
        "graph": graph.model_dump(mode="json"),
    }
    atomic_write_yaml(version_path, version_data)

    return GraphVersionInfo(
        version_id=version_id,
        created_at=version_data["created_at"],
        created_by=created_by,
        description=description,
        filename=filename,
    )


def list_versions() -> list[GraphVersionInfo]:
    versions_dir = get_versions_dir()
    results: list[GraphVersionInfo] = []

    for path in sorted(versions_dir.glob("*.yaml"), reverse=True):
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        results.append(
            GraphVersionInfo(
                version_id=data.get("version_id", path.stem),
                created_at=data.get("created_at", ""),
                created_by=data.get("created_by", ""),
                description=data.get("description", ""),
                filename=path.name,
            )
        )
    return results


def get_version(version_id: str) -> GraphVersionDetail:
    versions_dir = get_versions_dir()
    for path in versions_dir.glob("*.yaml"):
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if data.get("version_id") == version_id:
            graph = GraphConfig.model_validate(data["graph"])
            return GraphVersionDetail(
                version_id=data["version_id"],
                created_at=data["created_at"],
                created_by=data["created_by"],
                description=data.get("description", ""),
                filename=path.name,
                graph=graph,
            )
    raise GraphNotFoundError(f"Version not found: {version_id}")


def restore_version(version_id: str) -> SaveGraphResponse:
    detail = get_version(version_id)
    return save_active_graph(detail.graph)
