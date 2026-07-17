from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.core.config.loader import load_config, reset_config_cache
from app.core.exceptions import (
    ConfigFileNotFoundError,
    ConfigError,
    DuplicateIdError,
    InvalidYamlError,
    UnknownInsuranceTypeError,
    UnknownModelError,
)
from app.main import app


@pytest.fixture(autouse=True)
def clear_config_cache():
    reset_config_cache()
    yield
    reset_config_cache()


class TestLoadConfig:
    def test_load_valid_config(self, project_root: Path):
        config = load_config(project_root)

        assert config.app.app.name == "Insurance AI Agent"
        assert config.app.app.debug is True
        assert config.app.backend.url == "http://localhost:8000"
        assert config.models.default_model == "gpt-4o-mini"
        assert config.models.defaults.temperature == 0.2
        assert config.models.defaults.timeout_seconds == 60
        assert config.models.defaults.max_retries == 3
        assert len(config.insurance_types.insurance_types) == 3
        assert len(config.methodologist_groups.groups) == 3
        assert len(config.agents.agents) == 6
        assert config.storage.vector_index.engine == "faiss"
        assert config.storage.rag.top_k == 5

    def test_paths_resolved_relative_to_project_root(self, project_root: Path):
        config = load_config(project_root)

        assert config.paths.data == (project_root / "data").resolve()
        assert config.paths.documents == (project_root / "documents").resolve()
        assert config.paths.prompts == (project_root / "prompts").resolve()
        assert config.paths.graphs == (project_root / "graphs").resolve()
        assert config.paths.logs == (project_root / "logs").resolve()
        assert config.paths.indexes == (project_root / "indexes").resolve()

    def test_paths_independent_of_cwd(self, project_root: Path, tmp_path: Path):
        import os

        original_cwd = Path.cwd()
        os.chdir(tmp_path)
        try:
            config = load_config(project_root)
            assert config.paths.data == (project_root / "data").resolve()
        finally:
            os.chdir(original_cwd)

    def test_methodologist_group_mapping(self, project_root: Path):
        config = load_config(project_root)

        assert config.get_methodologist_group_for_insurance("osago") == "osago_team"
        assert config.get_methodologist_group_for_insurance("kasko") == "kasko_team"
        assert config.get_methodologist_group_for_insurance("dms") == "dms_team"
        assert config.get_methodologist_group_for_insurance("unknown") is None

    def test_summary_excludes_secrets(self, project_root: Path):
        config = load_config(project_root)
        summary = config.to_summary()
        payload = summary.model_dump()

        assert "openai_api_key" not in payload
        assert "api_key" not in str(payload).lower() or "secrets_configured" in payload
        assert "OPENROUTER_API_KEY" in summary.secrets_configured
        assert isinstance(summary.secrets_configured["OPENROUTER_API_KEY"], bool)

    def test_missing_config_file(self, valid_config_root: Path):
        (valid_config_root / "config" / "models.yaml").unlink()

        with pytest.raises(ConfigFileNotFoundError, match="models.yaml"):
            load_config(valid_config_root)

    def test_invalid_yaml(self, valid_config_root: Path):
        path = valid_config_root / "config" / "models.yaml"
        path.write_text("default_model: [\n  broken\n", encoding="utf-8")

        with pytest.raises(InvalidYamlError, match="models.yaml"):
            load_config(valid_config_root)

    def test_unknown_default_model(self, valid_config_root: Path):
        path = valid_config_root / "config" / "models.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["default_model"] = "nonexistent-model"
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(UnknownModelError, match="nonexistent-model"):
            load_config(valid_config_root)

    def test_unknown_agent_model(self, valid_config_root: Path):
        path = valid_config_root / "config" / "agents.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["agents"]["router"]["model"] = "unknown-model"
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(UnknownModelError, match="unknown-model"):
            load_config(valid_config_root)

    def test_unknown_insurance_type_in_group(self, valid_config_root: Path):
        path = valid_config_root / "config" / "methodologist_groups.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["groups"][0]["insurance_types"].append("invalid_type")
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(UnknownInsuranceTypeError, match="invalid_type"):
            load_config(valid_config_root)

    def test_duplicate_insurance_type_id(self, valid_config_root: Path):
        path = valid_config_root / "config" / "insurance_types.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["insurance_types"].append(
            {
                "id": "osago",
                "name": "Дубликат ОСАГО",
                "documents_subdir": "osago_dup",
            }
        )
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(DuplicateIdError, match="osago"):
            load_config(valid_config_root)

    def test_duplicate_methodologist_group_id(self, valid_config_root: Path):
        path = valid_config_root / "config" / "methodologist_groups.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["groups"].append(
            {
                "id": "osago_team",
                "name": "Дубликат группы",
                "insurance_types": ["osago"],
            }
        )
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(DuplicateIdError, match="osago_team"):
            load_config(valid_config_root)

    def test_insurance_type_assigned_to_multiple_groups(self, valid_config_root: Path):
        path = valid_config_root / "config" / "methodologist_groups.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["groups"][1]["insurance_types"].append("osago")
        path.write_text(yaml.dump(data, allow_unicode=True), encoding="utf-8")

        with pytest.raises(ConfigError, match="назначен нескольким группам"):
            load_config(valid_config_root)


class TestConfigSummaryEndpoint:
    def test_get_config_summary(self, project_root: Path):
        client = TestClient(app)
        response = client.get("/api/config/summary")

        assert response.status_code == 200
        data = response.json()

        assert data["app"]["name"] == "Insurance AI Agent"
        assert data["default_model"] == "gpt-4o-mini"
        assert "gpt-4o" in data["available_models"]
        assert data["model_defaults"]["temperature"] == 0.2
        assert "router" in data["agents"]
        assert len(data["insurance_types"]) == 3
        assert len(data["methodologist_groups"]) == 3
        assert data["vector_index"]["engine"] == "faiss"
        assert data["rag"]["top_k"] == 5
        assert "OPENROUTER_API_KEY" in data["secrets_configured"]
        assert "sk-" not in str(data)
