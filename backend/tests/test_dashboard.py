import os
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.paths import get_data_dir, get_logs_dir
from app.main import app
from app.storage.json_store import write_json

client = TestClient(app)
SESSION = "X-Session-Token"
DATA_DIR = get_data_dir()


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


@pytest.fixture
def sample_data(tmp_path: Path):
    backup_dir = tmp_path / "data_backup"
    backup_dir.mkdir()
    for name in ("questions.json", "tasks.json", "feedback.json", "knowledge.json", "documents.json"):
        src = DATA_DIR / name
        if src.exists():
            shutil.copy(src, backup_dir / name)

    now = datetime.now(UTC)
    questions = [
        {
            "id": "q_dash_1",
            "user_id": "emp-001",
            "question": "Срок ОСАГО",
            "created_at": now.isoformat(),
            "insurance_type": "osago",
            "topic": "сроки",
            "quality_decision": "deliver_answer",
            "final_answer": "Ответ",
            "final_answer_type": "automated",
        },
        {
            "id": "q_dash_2",
            "user_id": "emp-001",
            "question": "КАСКО",
            "created_at": now.isoformat(),
            "insurance_type": "kasko",
            "topic": "выплаты",
            "quality_decision": "escalate_methodologist",
        },
    ]
    tasks = [
        {
            "id": "task_dash_1",
            "question_id": "q_dash_2",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "created_by": "admin-001",
            "insurance_type": "kasko",
            "topic": "выплаты",
            "methodologist_group": "kasko_team",
            "status": "new",
            "employee_id": "emp-001",
            "due_at": (now - timedelta(hours=1)).isoformat(),
            "assigned_to": "meth-002",
            "audit_log": [],
            "comments": [],
            "metadata": {},
        }
    ]
    feedback = [
        {"id": "fb1", "question_id": "q_dash_1", "user_id": "emp-001", "rating": "positive", "created_at": now.isoformat()},
        {"id": "fb2", "question_id": "q_dash_2", "user_id": "emp-001", "rating": "negative", "reason": "incomplete", "created_at": now.isoformat()},
    ]
    knowledge = [{"id": "k1", "status": "active", "insurance_types": ["osago"], "created_at": now.isoformat(), "knowledge_type": "faq", "metadata": {}}]
    documents = [{
        "id": "d1", "title": "Test doc", "insurance_types": ["osago"], "file_path": "documents/osago/test.md",
        "file_type": "md", "version": "1.0", "status": "active", "effective_from": "2024-01-01",
        "effective_to": None, "uploaded_at": now.isoformat(), "updated_at": now.isoformat(),
        "indexed_at": now.isoformat(), "metadata": {},
    }]
    write_json(DATA_DIR / "questions.json", questions)
    write_json(DATA_DIR / "tasks.json", tasks)
    write_json(DATA_DIR / "feedback.json", feedback)
    write_json(DATA_DIR / "knowledge.json", knowledge)
    write_json(DATA_DIR / "documents.json", documents)

    log = get_logs_dir() / "agent_runs.jsonl"
    log_backup = backup_dir / "agent_runs.jsonl"
    if log.exists():
        shutil.copy(log, log_backup)
    log.write_text(
        "\n".join([
            json.dumps({"agent_id": "router", "user_id": "emp-001", "started_at": now.isoformat(), "duration_ms": 10, "status": "success", "mock_mode": True, "output": {"insurance_type": "osago", "route": "retrieval", "routing_confidence": "high"}}),
            json.dumps({"agent_id": "quality", "user_id": "emp-001", "started_at": now.isoformat(), "duration_ms": 5, "status": "success", "mock_mode": True, "decision": "deliver_answer"}),
            json.dumps({"agent_id": "retrieval", "user_id": "emp-001", "started_at": now.isoformat(), "duration_ms": 20, "status": "success", "mock_mode": True, "returned_count": 2, "search_mode": "hybrid", "source_ids": ["doc-osago-001_0"]}),
        ]) + "\n",
        encoding="utf-8",
    )

    yield

    for name in ("questions.json", "tasks.json", "feedback.json", "knowledge.json", "documents.json"):
        bak = backup_dir / name
        if bak.exists():
            shutil.copy(bak, DATA_DIR / name)
    if log_backup.exists():
        shutil.copy(log_backup, log)


class TestDashboardAccess:
    def test_employee_forbidden(self):
        token = _login("emp-001")
        r = client.get("/api/dashboard/summary", headers={SESSION: token})
        assert r.status_code == 403

    def test_admin_summary(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/summary", headers={SESSION: token})
        assert r.status_code == 200
        data = r.json()
        assert data["total_requests"] >= 1
        assert "positive_ratings" in data

    def test_methodologist_restricted(self, sample_data):
        token = _login("meth-001")
        r = client.get("/api/dashboard/summary", headers={SESSION: token})
        assert r.status_code == 200


class TestDashboardMetrics:
    def test_filter_insurance_type(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/summary?insurance_type=osago", headers={SESSION: token})
        assert r.status_code == 200

    def test_agents_metrics(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/agents", headers={SESSION: token})
        assert r.status_code == 200
        agents = r.json()
        assert any(a["agent_id"] == "router" for a in agents)

    def test_quality_decisions(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/quality", headers={SESSION: token})
        assert r.status_code == 200
        assert "quality" in r.json()

    def test_problem_topics(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/problem-topics", headers={SESSION: token})
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_timeseries(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/timeseries?interval=day", headers={SESSION: token})
        assert r.status_code == 200
        assert "requests" in r.json()

    def test_feedback_analytics(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/feedback", headers={SESSION: token})
        assert r.status_code == 200
        assert r.json()["negative"] >= 1

    def test_knowledge_metrics(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/knowledge", headers={SESSION: token})
        assert r.status_code == 200
        assert r.json()["active"] >= 1

    def test_documents_metrics(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/documents", headers={SESSION: token})
        assert r.status_code == 200


class TestDashboardCacheExport:
    def test_cache_rebuild(self, sample_data):
        token = _login("admin-001")
        r = client.post("/api/dashboard/cache/rebuild", headers={SESSION: token})
        assert r.status_code == 200
        assert r.json()["duration_ms"] >= 0

    def test_cache_status(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/cache/status", headers={SESSION: token})
        assert r.status_code == 200

    def test_export_csv_no_secrets(self, sample_data):
        token = _login("admin-001")
        r = client.get("/api/dashboard/export.csv", headers={SESSION: token})
        assert r.status_code == 200
        body = r.text
        assert "OPENAI" not in body
        assert "sk-" not in body
        assert "total_requests" in body


class TestFeedbackAPI:
    def test_submit_and_update(self, sample_data):
        token = _login("emp-001")
        r = client.post(
            "/api/feedback",
            headers={SESSION: token},
            json={"question_id": "q_dash_1", "rating": "positive"},
        )
        assert r.status_code == 201
        r2 = client.post(
            "/api/feedback",
            headers={SESSION: token},
            json={"question_id": "q_dash_1", "rating": "negative", "reason": "incorrect"},
        )
        assert r2.status_code == 201
        assert r2.json()["rating"] == "negative"

    def test_admin_cannot_submit(self, sample_data):
        token = _login("admin-001")
        r = client.post(
            "/api/feedback",
            headers={SESSION: token},
            json={"question_id": "q_dash_1", "rating": "positive"},
        )
        assert r.status_code == 403


class TestPartialData:
    def test_corrupted_agent_run_line(self, sample_data, tmp_path):
        log = get_logs_dir() / "agent_runs.jsonl"
        log.write_text(log.read_text(encoding="utf-8") + "not-json\n", encoding="utf-8")
        token = _login("admin-001")
        r = client.get("/api/dashboard/summary", headers={SESSION: token})
        assert r.status_code == 200
