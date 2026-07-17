from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from app.core.config.models import (
    AgentsYamlConfig,
    AppYamlConfig,
    ConfigSummary,
    InsuranceTypesYamlConfig,
    MethodologistGroupsYamlConfig,
    ModelsYamlConfig,
    QualityYamlConfig,
    ResolvedPaths,
    StorageYamlConfig,
    TasksYamlConfig,
    KnowledgeYamlConfig,
)
from app.core.env import EnvSettings
from app.core.exceptions import (
    ConfigError,
    ConfigFileNotFoundError,
    DuplicateIdError,
    InvalidYamlError,
    UnknownInsuranceTypeError,
    UnknownModelError,
)
from app.core.paths import get_project_root

T = TypeVar("T", bound=BaseModel)

CONFIG_FILES = {
    "app": "app.yaml",
    "models": "models.yaml",
    "insurance_types": "insurance_types.yaml",
    "methodologist_groups": "methodologist_groups.yaml",
    "agents": "agents.yaml",
    "storage": "storage.yaml",
    "quality": "quality.yaml",
    "tasks": "tasks.yaml",
    "knowledge": "knowledge.yaml",
}


class AppConfig:
    """Загруженная и проверенная конфигурация приложения."""

    def __init__(
        self,
        project_root: Path,
        app: AppYamlConfig,
        models: ModelsYamlConfig,
        insurance_types: InsuranceTypesYamlConfig,
        methodologist_groups: MethodologistGroupsYamlConfig,
        agents: AgentsYamlConfig,
        storage: StorageYamlConfig,
        quality: QualityYamlConfig,
        tasks: TasksYamlConfig,
        knowledge: KnowledgeYamlConfig,
        env: EnvSettings,
    ) -> None:
        self.project_root = project_root
        self.app = app
        self.models = models
        self.insurance_types = insurance_types
        self.methodologist_groups = methodologist_groups
        self.agents = agents
        self.storage = storage
        self.quality = quality
        self.tasks = tasks
        self.knowledge = knowledge
        self.env = env
        self._resolved_paths = self._resolve_paths()

    def _resolve_paths(self) -> ResolvedPaths:
        paths = self.app.paths
        root = self.project_root
        return ResolvedPaths(
            data=(root / paths.data).resolve(),
            logs=(root / paths.logs).resolve(),
            prompts=(root / paths.prompts).resolve(),
            graphs=(root / paths.graphs).resolve(),
            documents=(root / paths.documents).resolve(),
            knowledge=(root / paths.knowledge).resolve(),
            indexes=(root / self.storage.vector_index.index_dir).resolve(),
            config=(root / paths.config).resolve(),
        )

    @property
    def paths(self) -> ResolvedPaths:
        return self._resolved_paths

    def resolve_path(self, relative: str) -> Path:
        return (self.project_root / relative).resolve()

    def get_insurance_type_ids(self) -> set[str]:
        return {item.id for item in self.insurance_types.insurance_types}

    def get_model_ids(self) -> set[str]:
        return set(self.models.models.keys())

    def get_methodologist_group_for_insurance(self, insurance_type_id: str) -> str | None:
        for group in self.methodologist_groups.groups:
            if insurance_type_id in group.insurance_types:
                return group.id
        return None

    def to_summary(self) -> ConfigSummary:
        configured_secrets: dict[str, bool] = {}
        for model_def in self.models.models.values():
            configured_secrets[model_def.api_key_env] = self.env.is_configured(
                model_def.api_key_env
            )

        return ConfigSummary(
            app=self.app.app,
            backend=self.app.backend,
            frontend=self.app.frontend,
            paths={
                "data": str(self.paths.data),
                "logs": str(self.paths.logs),
                "prompts": str(self.paths.prompts),
                "graphs": str(self.paths.graphs),
                "documents": str(self.paths.documents),
                "knowledge": str(self.paths.knowledge),
                "indexes": str(self.paths.indexes),
                "config": str(self.paths.config),
            },
            default_model=self.models.default_model,
            available_models=sorted(self.models.models.keys()),
            model_defaults=self.models.defaults,
            agents=self.agents.agents,
            insurance_types=self.insurance_types.insurance_types,
            methodologist_groups=self.methodologist_groups.groups,
            vector_index=self.storage.vector_index,
            rag=self.storage.rag,
            embeddings=self.storage.embeddings,
            hybrid_search=self.storage.hybrid_search,
            evidence=self.storage.evidence,
            secrets_configured=configured_secrets,
        )


def _load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigFileNotFoundError(str(path))
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise InvalidYamlError(str(path), str(exc)) from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise InvalidYamlError(str(path), "корневой элемент должен быть объектом (mapping)")
    return data


def _parse_yaml(path: Path, model: type[T]) -> T:
    data = _load_yaml_file(path)
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(
            f"Ошибка валидации конфигурации в файле {path}: {exc}"
        ) from exc


def _check_duplicate_ids(items: list[Any], id_attr: str, entity_name: str) -> None:
    seen: set[str] = set()
    for item in items:
        item_id = getattr(item, id_attr)
        if item_id in seen:
            raise DuplicateIdError(entity_name, item_id)
        seen.add(item_id)


def _validate_cross_references(config: AppConfig) -> None:
    model_ids = config.get_model_ids()
    insurance_ids = config.get_insurance_type_ids()

    if config.models.default_model not in model_ids:
        raise UnknownModelError(config.models.default_model, "default_model")

    for agent_name, agent_cfg in config.agents.agents.items():
        if agent_cfg.model not in model_ids:
            raise UnknownModelError(agent_cfg.model, f"агент '{agent_name}'")

    _check_duplicate_ids(
        config.insurance_types.insurance_types, "id", "insurance_types"
    )
    _check_duplicate_ids(
        config.methodologist_groups.groups, "id", "methodologist_groups"
    )

    assigned_insurance: dict[str, str] = {}
    for group in config.methodologist_groups.groups:
        for type_id in group.insurance_types:
            if type_id not in insurance_ids:
                raise UnknownInsuranceTypeError(
                    type_id, f"группа методологов '{group.id}'"
                )
            if type_id in assigned_insurance:
                raise ConfigError(
                    f"Вид страхования '{type_id}' назначен нескольким группам: "
                    f"'{assigned_insurance[type_id]}' и '{group.id}'"
                )
            assigned_insurance[type_id] = group.id

    if config.storage.vector_index.engine not in ("faiss", "chroma"):
        raise ConfigError(
            f"Неподдерживаемый движок векторного индекса: "
            f"{config.storage.vector_index.engine}. Допустимо: faiss, chroma"
        )


def load_config(project_root: Path | None = None) -> AppConfig:
    root = (project_root or get_project_root()).resolve()
    config_dir = root / "config"

    app_config = _parse_yaml(config_dir / CONFIG_FILES["app"], AppYamlConfig)
    models_config = _parse_yaml(config_dir / CONFIG_FILES["models"], ModelsYamlConfig)
    insurance_config = _parse_yaml(
        config_dir / CONFIG_FILES["insurance_types"], InsuranceTypesYamlConfig
    )
    groups_config = _parse_yaml(
        config_dir / CONFIG_FILES["methodologist_groups"],
        MethodologistGroupsYamlConfig,
    )
    agents_config = _parse_yaml(config_dir / CONFIG_FILES["agents"], AgentsYamlConfig)
    storage_config = _parse_yaml(
        config_dir / CONFIG_FILES["storage"], StorageYamlConfig
    )
    quality_config = _parse_yaml(
        config_dir / CONFIG_FILES["quality"], QualityYamlConfig
    )
    tasks_config = _parse_yaml(
        config_dir / CONFIG_FILES["tasks"], TasksYamlConfig
    )
    knowledge_config = _parse_yaml(
        config_dir / CONFIG_FILES["knowledge"], KnowledgeYamlConfig
    )

    env = EnvSettings()

    config = AppConfig(
        project_root=root,
        app=app_config,
        models=models_config,
        insurance_types=insurance_config,
        methodologist_groups=groups_config,
        agents=agents_config,
        storage=storage_config,
        quality=quality_config,
        tasks=tasks_config,
        knowledge=knowledge_config,
        env=env,
    )
    _validate_cross_references(config)
    return config


@lru_cache
def get_config() -> AppConfig:
    return load_config()


def reset_config_cache() -> None:
    get_config.cache_clear()
