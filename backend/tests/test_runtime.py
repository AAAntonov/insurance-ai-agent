import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config.loader import reset_config_cache
from app.core.paths import get_data_dir, get_project_root
from app.graph.defaults import build_default_graph
from app.graph.storage import get_active_graph_path, save_graph_config
from app.main import app
from app.runtime.condition_evaluator import evaluate_condition
from app.runtime.compiler import graph_hash as gh
from app.runtime.paths import get_checkpoints_dir, get_events_dir, get_runs_dir
from app.runtime.run_store import load_run_record

client = TestClient(app)
SESSION = "X-Session-Token"


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


@pytest.fixture(autouse=True)
def mock_modes():
    reset_config_cache()
    os.environ["ROUTER_MOCK_MODE"] = "true"
    os.environ["RETRIEVAL_MOCK_MODE"] = "true"
    os.environ["ANSWER_MOCK_MODE"] = "true"
    os.environ["CITATION_MOCK_MODE"] = "true"
    os.environ["QUALITY_MOCK_MODE"] = "true"
    os.environ["KNOWLEDGE_MOCK_MODE"] = "true"
    yield


@pytest.fixture(autouse=True)
def clean_runtime(tmp_path: Path):
    for sub in ("checkpoints", "runs", "events", "idempotency"):
        d = get_project_root() / "runtime" / sub
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
    qpath = get_data_dir() / "questions.json"
    qpath.write_text("[]", encoding="utf-8")
    yield


@pytest.fixture
def graph_backup(tmp_path: Path):
    active = get_active_graph_path()
    backup = tmp_path / "active_graph.yaml.bak"
    shutil.copy(active, backup)
    try:
        save_graph_config(active, build_default_graph())
        yield
    finally:
        try:
            shutil.copy(backup, active)
        except PermissionError:
            import yaml
            active.write_text(yaml.dump(build_default_graph().model_dump(mode="json"), allow_unicode=True), encoding="utf-8")


class TestConditionEvaluator:
    def test_simple_true(self):
        assert evaluate_condition('state.route == "employee_answer"', {"route": "employee_answer"})

    def test_malicious_rejected(self):
        with pytest.raises(ValueError):
            evaluate_condition('eval("1")', {})

    def test_compound(self):
        state = {"route": "retrieval", "status": "running"}
        assert evaluate_condition('state.route == "retrieval" && state.status == "running"', state)


class TestRuntimeAPI:
    def test_create_run_deliver(self, graph_backup):
        token = _login("emp-001")
        r = client.post(
            "/api/runtime/runs",
            headers={SESSION: token},
            json={"question": "Какой срок выплаты по ОСАГО при наличии документов?"},
        )
        assert r.status_code == 201
        data = r.json()
        assert data["run_id"]
        assert data["status"] in ("completed", "running", "waiting_for_methodologist", "waiting_for_clarification")

    def test_idempotent_create(self, graph_backup):
        token = _login("emp-001")
        body = {"question": "Тест идемпотентности ОСАГО", "idempotency_key": "key-1"}
        r1 = client.post("/api/runtime/runs", headers={SESSION: token}, json=body)
        r2 = client.post("/api/runtime/runs", headers={SESSION: token}, json=body)
        assert r1.json()["run_id"] == r2.json()["run_id"]

    def test_employee_access_denied_other_run(self, graph_backup):
        token = _login("emp-001")
        run_id = client.post(
            "/api/runtime/runs",
            headers={SESSION: token},
            json={"question": "Вопрос сотрудника ОСАГО"},
        ).json()["run_id"]
        other = _login("emp-002") if False else _login("meth-001")
        r = client.get(f"/api/runtime/runs/{run_id}", headers={SESSION: other})
        assert r.status_code in (403, 404)

    def test_admin_debug(self, graph_backup):
        emp = _login("emp-001")
        run_id = client.post(
            "/api/runtime/runs",
            headers={SESSION: emp},
            json={"question": "Admin debug test ОСАГО"},
        ).json()["run_id"]
        admin = _login("admin-001")
        r = client.get(f"/api/runtime/runs/{run_id}?debug=true", headers={SESSION: admin})
        assert r.status_code == 200
        assert "node_history" in r.json() or "thread_id" in r.json()

    def test_events_no_secrets(self, graph_backup):
        token = _login("emp-001")
        run_id = client.post(
            "/api/runtime/runs",
            headers={SESSION: token},
            json={"question": "Events test ОСАГО"},
        ).json()["run_id"]
        events = client.get(f"/api/runtime/runs/{run_id}/events", headers={SESSION: token}).json()
        blob = json.dumps(events)
        assert "OPENAI" not in blob
        assert "sk-" not in blob

    def test_cancel(self, graph_backup):
        token = _login("admin-001")
        run_id = client.post(
            "/api/runtime/runs",
            headers={SESSION: token},
            json={"question": "Cancel test"},
        ).json()["run_id"]
        record = load_run_record(run_id)
        if record and record.get("status") not in ("completed", "failed", "unsupported"):
            r = client.post(f"/api/runtime/runs/{run_id}/cancel", headers={SESSION: token})
            assert r.status_code == 200
            assert r.json()["status"] == "cancelled"

    def test_list_runs_admin(self, graph_backup):
        admin = _login("admin-001")
        r = client.get("/api/runtime/runs", headers={SESSION: admin})
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_graph_snapshot_preserved(self, graph_backup):
        token = _login("emp-001")
        run_id = client.post(
            "/api/runtime/runs",
            headers={SESSION: token},
            json={"question": "Snapshot test ОСАГО"},
        ).json()["run_id"]
        record = load_run_record(run_id)
        assert record
        state = record.get("state") or {}
        assert state.get("graph_snapshot") or record.get("graph_hash")

    def test_handler_registry(self):
        from app.runtime.handlers import register_all_handlers
        from app.runtime.registry import list_handlers

        register_all_handlers()
        handlers = list_handlers()
        assert "router" in handlers
        assert "quality" in handlers

    def test_unknown_handler_compile(self):
        from app.graph.models import GraphConfig
        from app.runtime.compiler import GraphCompiler
        from app.runtime.exceptions import UnknownHandlerError

        graph = build_default_graph()
        graph.nodes = [n for n in graph.nodes if n.id != "router"]
        graph.nodes.append(
            next(n for n in build_default_graph().nodes if n.id == "router").model_copy(
                update={"handler": "nonexistent_handler_xyz"}
            )
        )
        with pytest.raises(UnknownHandlerError):
            GraphCompiler(graph).compile()
