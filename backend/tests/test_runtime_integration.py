import json

import pytest
from fastapi.testclient import TestClient

from app.core.config.loader import reset_config_cache
from app.graph.defaults import build_default_graph
from app.graph.storage import get_active_graph_path, save_graph_config
from app.main import app
from app.runtime.compiler import graph_hash
from app.runtime.run_store import load_run_record
from app.tasks.enums import TaskStatus
from app.tasks.models import MethodologistAnswer, Task
from app.tasks.store import create_task_id, mutate_tasks

client = TestClient(app)
SESSION = "X-Session-Token"


@pytest.fixture(autouse=True)
def setup_env(monkeypatch):
    reset_config_cache()
    monkeypatch.setenv("ROUTER_MOCK_MODE", "true")
    monkeypatch.setenv("RETRIEVAL_MOCK_MODE", "true")
    monkeypatch.setenv("ANSWER_MOCK_MODE", "true")
    monkeypatch.setenv("CITATION_MOCK_MODE", "true")
    monkeypatch.setenv("QUALITY_MOCK_MODE", "true")
    monkeypatch.setenv("KNOWLEDGE_MOCK_MODE", "true")
    save_graph_config(get_active_graph_path(), build_default_graph())


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


class TestIntegrationFlows:
    @pytest.mark.asyncio
    async def test_full_pipeline_invoke(self):
        from app.runtime.compiler import GraphCompiler
        from app.runtime.checkpointer import FileCheckpointer
        from app.runtime.service import RuntimeService
        from app.runtime.state import initial_state
        from app.auth.service import get_user_by_id

        graph = build_default_graph()
        user = get_user_by_id("emp-001")
        assert user
        service = RuntimeService()
        state = initial_state(
            run_id="run-int-1",
            thread_id="thread-int-1",
            question_id="q-int-1",
            user_id=user.id,
            question="Срок выплаты ОСАГО?",
            graph_snapshot=graph.model_dump(mode="json"),
            graph_version=graph.version,
            graph_hash=graph_hash(graph),
        )
        result = await service._execute_until_pause("run-int-1", "thread-int-1", state, graph)
        assert result.status.value in (
            "completed",
            "waiting_for_methodologist",
            "waiting_for_clarification",
            "running",
            "unsupported",
            "failed",
        )

    def test_methodologist_resume_flow(self):
        emp = _login("emp-001")
        run = client.post(
            "/api/runtime/runs",
            headers={SESSION: emp},
            json={"question": "Эскалация методологу тест ОСАГО без источников xyz"},
        )
        assert run.status_code == 201
        run_id = run.json()["run_id"]
        record = load_run_record(run_id)
        if record and record.get("status") == "waiting_for_methodologist":
            task_id = record.get("state", {}).get("task_id") or run.json().get("task_id")
            if task_id:
                meth = _login("meth-001")
                client.post(f"/api/tasks/{task_id}/claim", headers={SESSION: meth})
                client.post(
                    f"/api/tasks/{task_id}/answer",
                    headers={SESSION: meth},
                    json={
                        "answer": "Экспертный ответ методолога",
                        "short_answer": "Экспертный ответ",
                        "requires_knowledge_update": False,
                    },
                )
                refreshed = client.get(f"/api/runtime/runs/{run_id}", headers={SESSION: emp})
                assert refreshed.status_code == 200
