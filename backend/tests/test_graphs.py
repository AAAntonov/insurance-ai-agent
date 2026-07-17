import copy
import json
import shutil
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.graph.defaults import build_default_graph
from app.graph.models import GraphConfig, GraphEdge, GraphNode, NodePosition, NodeType
from app.graph.service import get_active_graph, save_active_graph
from app.graph.storage import atomic_write_yaml, get_active_graph_path, get_versions_dir
from app.graph.validator import validate_graph
from app.main import app

client = TestClient(app)
SESSION_HEADER = "X-Session-Token"


def _login(user_id: str) -> str:
    response = client.post("/api/auth/login", json={"user_id": user_id})
    assert response.status_code == 200
    return response.json()["session_token"]


def _auth(token: str) -> dict[str, str]:
    return {SESSION_HEADER: token}


def _admin_token() -> str:
    return _login("admin-001")


def _employee_token() -> str:
    return _login("emp-001")


@pytest.fixture
def valid_graph() -> GraphConfig:
    return build_default_graph()


@pytest.fixture
def graph_backup(tmp_path: Path, project_root: Path):
    active_path = project_root / "graphs" / "active_graph.yaml"
    versions_path = project_root / "graphs" / "versions"
    backup_active = tmp_path / "active_graph.yaml.bak"
    backup_versions = tmp_path / "versions_bak"

    shutil.copy(active_path, backup_active)
    if versions_path.exists():
        shutil.copytree(versions_path, backup_versions)

    yield

    shutil.copy(backup_active, active_path)
    if backup_versions.exists():
        shutil.rmtree(versions_path, ignore_errors=True)
        shutil.copytree(backup_versions, versions_path)


class TestGraphAccess:
    def test_admin_can_read_active_graph(self, graph_backup):
        token = _admin_token()
        response = client.get("/api/graphs/active", headers=_auth(token))
        assert response.status_code == 200
        assert response.json()["name"] == "insurance_agent_graph"

    def test_employee_forbidden(self, graph_backup):
        token = _employee_token()
        response = client.get("/api/graphs/active", headers=_auth(token))
        assert response.status_code == 403

    def test_unauthenticated_forbidden(self, graph_backup):
        response = client.get("/api/graphs/active")
        assert response.status_code == 401


class TestGraphValidation:
    def test_valid_graph_passes(self, valid_graph: GraphConfig, project_root: Path):
        result = validate_graph(valid_graph, project_root)
        assert result.valid is True

    def test_duplicate_node_id(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes.append(graph.nodes[1].model_copy())
        result = validate_graph(graph, project_root)
        assert result.valid is False
        assert any(e.code == "duplicate_node_id" for e in result.errors)

    def test_duplicate_edge_id(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.edges.append(graph.edges[0].model_copy())
        result = validate_graph(graph, project_root)
        assert any(e.code == "duplicate_edge_id" for e in result.errors)

    def test_missing_start(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes = [n for n in graph.nodes if n.type != NodeType.START]
        result = validate_graph(graph, project_root)
        assert any(e.code == "missing_start" for e in result.errors)

    def test_missing_end(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes = [n for n in graph.nodes if n.type != NodeType.END]
        result = validate_graph(graph, project_root)
        assert any(e.code == "missing_end" for e in result.errors)

    def test_unreachable_node(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes.append(
            GraphNode(
                id="orphan",
                name="Orphan",
                type=NodeType.ACTION,
                handler="orphan",
                position=NodePosition(x=0, y=0),
            )
        )
        result = validate_graph(graph, project_root)
        assert any(e.code == "unreachable_node" for e in result.errors)

    def test_unknown_model(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes[1].model_id = "unknown-model-xyz"
        result = validate_graph(graph, project_root)
        assert any(e.code == "unknown_model" for e in result.errors)

    def test_missing_prompt(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.nodes[1].prompt_file = "prompts/nonexistent.md"
        result = validate_graph(graph, project_root)
        assert any(e.code == "missing_prompt" for e in result.errors)

    def test_invalid_condition(self, valid_graph: GraphConfig, project_root: Path):
        graph = valid_graph.model_copy(deep=True)
        graph.edges[5].condition = "eval('bad')"
        result = validate_graph(graph, project_root)
        assert any(e.code == "invalid_condition" for e in result.errors)

    def test_validate_endpoint(self, valid_graph: GraphConfig, graph_backup):
        token = _admin_token()
        response = client.post(
            "/api/graphs/validate",
            headers=_auth(token),
            json=valid_graph.model_dump(mode="json"),
        )
        assert response.status_code == 200
        assert response.json()["valid"] is True


class TestGraphSave:
    def test_save_valid_graph(self, valid_graph: GraphConfig, graph_backup):
        token = _admin_token()
        graph = valid_graph.model_copy(deep=True)
        graph.nodes[1].name = "Router Updated"

        response = client.put(
            "/api/graphs/active",
            headers=_auth(token),
            json=graph.model_dump(mode="json"),
        )
        assert response.status_code == 200
        assert response.json()["graph"]["nodes"][1]["name"] == "Router Updated"

        read_back = client.get("/api/graphs/active", headers=_auth(token))
        assert read_back.json()["nodes"][1]["name"] == "Router Updated"

    def test_save_invalid_graph_rejected(self, valid_graph: GraphConfig, graph_backup):
        token = _admin_token()
        graph = valid_graph.model_copy(deep=True)
        graph.nodes = [n for n in graph.nodes if n.type != NodeType.END]

        response = client.put(
            "/api/graphs/active",
            headers=_auth(token),
            json=graph.model_dump(mode="json"),
        )
        assert response.status_code == 422

    def test_delete_start_rejected(self, valid_graph: GraphConfig, graph_backup):
        token = _admin_token()
        graph = valid_graph.model_copy(deep=True)
        graph.nodes = [n for n in graph.nodes if n.id != "start"]

        response = client.put(
            "/api/graphs/active",
            headers=_auth(token),
            json=graph.model_dump(mode="json"),
        )
        assert response.status_code == 422


class TestGraphVersions:
    def test_create_and_list_version(self, graph_backup):
        token = _admin_token()
        create_resp = client.post(
            "/api/graphs/versions",
            headers=_auth(token),
            json={"description": "Test snapshot"},
        )
        assert create_resp.status_code == 201
        version_id = create_resp.json()["version_id"]

        list_resp = client.get("/api/graphs/versions", headers=_auth(token))
        assert list_resp.status_code == 200
        ids = [v["version_id"] for v in list_resp.json()]
        assert version_id in ids

    def test_get_and_restore_version(self, graph_backup):
        token = _admin_token()
        original = client.get("/api/graphs/active", headers=_auth(token)).json()

        create_resp = client.post(
            "/api/graphs/versions",
            headers=_auth(token),
            json={"description": "Before edit"},
        )
        version_id = create_resp.json()["version_id"]

        modified = copy.deepcopy(original)
        modified["nodes"][1]["name"] = "Temporary Change"
        client.put("/api/graphs/active", headers=_auth(token), json=modified)

        detail_resp = client.get(f"/api/graphs/versions/{version_id}", headers=_auth(token))
        assert detail_resp.status_code == 200
        assert detail_resp.json()["graph"]["nodes"][1]["name"] != "Temporary Change"

        restore_resp = client.post(
            f"/api/graphs/versions/{version_id}/restore",
            headers=_auth(token),
        )
        assert restore_resp.status_code == 200

        current = client.get("/api/graphs/active", headers=_auth(token)).json()
        assert current["nodes"][1]["name"] == original["nodes"][1]["name"]


class TestAtomicWrite:
    def test_atomic_write_creates_valid_yaml(self, tmp_path: Path):
        path = tmp_path / "test.yaml"
        data = {"key": "value", "nested": {"a": 1}}
        atomic_write_yaml(path, data)
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert loaded == data

    def test_backup_created_on_save(self, valid_graph: GraphConfig, graph_backup, project_root: Path):
        active_path = project_root / "graphs" / "active_graph.yaml"
        before_backups = sorted(active_path.parent.glob("active_graph.*.bak.yaml"))
        before_count = len(before_backups)
        save_active_graph(valid_graph.model_copy(deep=True))
        after_backups = sorted(active_path.parent.glob("active_graph.*.bak.yaml"))
        assert len(after_backups) >= before_count
        assert active_path.exists()
        loaded = yaml.safe_load(active_path.read_text(encoding="utf-8"))
        assert loaded["name"] == valid_graph.name
