from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from app.core.config import get_config
from app.core.env import get_env_settings
from app.core.paths import get_data_dir, get_graphs_dir, get_project_root
from app.graph.storage import get_active_graph_path, load_yaml_graph
from app.retrieval.index.store import index_exists, load_manifest


class StartupIssue(BaseModel):
    level: str
    code: str
    message: str


class HealthDetails(BaseModel):
    app: dict
    config: dict
    storage: dict
    graph: dict
    index: dict
    agents: dict
    runtime: dict
    secrets: dict
    demo_mode: bool
    warnings: list[StartupIssue] = Field(default_factory=list)
    fatal: list[StartupIssue] = Field(default_factory=list)
    checked_at: str


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        test = path / ".write_test"
        test.write_text("ok", encoding="utf-8")
        test.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def validate_startup() -> tuple[list[StartupIssue], list[StartupIssue]]:
    warnings: list[StartupIssue] = []
    fatal: list[StartupIssue] = []
    root = get_project_root()

    try:
        config = get_config()
    except Exception as exc:
        fatal.append(StartupIssue(level="fatal", code="config_load", message=str(exc)))
        return warnings, fatal

    for rel in ("data", "logs", "graphs", "runtime"):
        p = root / rel
        if not _writable(p):
            fatal.append(StartupIssue(level="fatal", code="storage_not_writable", message=f"Нет записи: {rel}/"))

    graph_path = get_active_graph_path()
    if not graph_path.exists():
        fatal.append(StartupIssue(level="fatal", code="graph_missing", message="active_graph.yaml не найден"))
    else:
        try:
            load_yaml_graph(graph_path)
        except Exception as exc:
            fatal.append(StartupIssue(level="fatal", code="graph_invalid", message=str(exc)))

    env = get_env_settings()
    if not env.demo_mode and not env.is_configured("OPENROUTER_API_KEY"):
        warnings.append(
            StartupIssue(
                level="warning",
                code="missing_api_key",
                message="API-ключ провайдера LLM не задан — агенты без mock mode не смогут вызывать модели",
            )
        )

    if not index_exists():
        warnings.append(
            StartupIssue(level="warning", code="index_missing", message="Поисковый индекс не создан")
        )

    for name in ("questions.json", "tasks.json", "documents.json", "knowledge.json", "users.json"):
        p = get_data_dir() / name
        if not p.exists():
            warnings.append(StartupIssue(level="warning", code="data_file_missing", message=f"Отсутствует {name}"))

    return warnings, fatal


def build_health_details() -> HealthDetails:
    warnings, fatal = validate_startup()
    config = get_config()
    env = get_env_settings()
    root = get_project_root()

    graph_info: dict = {"path": str(get_active_graph_path()), "valid": not any(i.code == "graph_invalid" for i in fatal)}
    try:
        graph = load_yaml_graph(get_active_graph_path())
        graph_info["version"] = graph.version
        graph_info["name"] = graph.name
    except Exception:
        graph_info["version"] = None

    index_info: dict = {"exists": index_exists()}
    if index_exists():
        try:
            m = load_manifest()
            index_info.update(
                {
                    "chunk_count": m.chunk_count,
                    "document_count": m.document_count,
                    "indexed_at": m.indexed_at,
                }
            )
        except Exception as exc:
            index_info["error"] = str(exc)

    agents_status = {
        "router": {"mock_mode": env.router_mock_mode or env.demo_mode},
        "retrieval": {"mock_mode": env.retrieval_mock_mode or env.demo_mode},
        "answer": {"mock_mode": env.answer_mock_mode or env.demo_mode},
        "citation": {"mock_mode": env.citation_mock_mode or env.demo_mode},
        "quality": {"mock_mode": env.quality_mock_mode or env.demo_mode},
        "knowledge": {"mock_mode": env.knowledge_mock_mode or env.demo_mode},
    }

    return HealthDetails(
        app={"name": config.app.app.name, "version": config.app.app.version},
        config={"config_dir": str(config.paths.config), "default_model": config.models.default_model},
        storage={
            "data": str(config.paths.data),
            "writable_data": _writable(config.paths.data),
            "writable_runtime": _writable(root / "runtime"),
        },
        graph=graph_info,
        index=index_info,
        agents=agents_status,
        runtime={"checkpoints": str(root / "runtime" / "checkpoints"), "runs": str(root / "runtime" / "runs")},
        secrets={
            "secrets_configured": {
                "openrouter": config.to_summary().secrets_configured.get("OPENROUTER_API_KEY", False),
            },
            "openrouter_configured": env.is_configured("OPENROUTER_API_KEY"),
        },
        demo_mode=env.demo_mode,
        warnings=warnings,
        fatal=fatal,
        checked_at=datetime.now(UTC).isoformat(),
    )
