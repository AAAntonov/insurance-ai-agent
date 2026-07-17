import json
import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.agents.knowledge.rules import process_knowledge
from app.agents.knowledge.schemas import KnowledgeAgentInput, KnowledgeRunRequest
from app.agents.knowledge.service import KnowledgeAgentService
from app.core.config.loader import reset_config_cache
from app.core.paths import get_data_dir, get_logs_dir
from app.knowledge.enums import KnowledgeStatus
from app.knowledge.exceptions import EmptyMethodologistAnswerError
from app.knowledge.schemas import KnowledgeApproveRequest, KnowledgeListFilters, KnowledgeUpdateRequest
from app.knowledge.service import KnowledgeBaseService
from app.knowledge.store import keyword_similarity
from app.main import app
from app.tasks.enums import TaskStatus
from app.tasks.models import MethodologistAnswer, Task
from app.tasks.store import create_task_id, mutate_tasks

client = TestClient(app)
SESSION = "X-Session-Token"


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


def _answer(**kw) -> MethodologistAnswer:
    d = dict(
        answer="По практике урегулирования ОСАГО срок выплаты может быть продлён.",
        short_answer="Срок может быть продлён",
        is_expert_opinion=True,
        requires_knowledge_update=True,
        knowledge_candidate_title="Экспертное знание: сроки ОСАГО",
    )
    d.update(kw)
    return MethodologistAnswer(**d)


def _answered_task(**kw) -> Task:
    now = datetime.now(UTC).isoformat()
    d = dict(
        id=create_task_id(),
        question_id="q_know_001",
        created_at=now,
        updated_at=now,
        created_by="emp-001",
        insurance_type="osago",
        topic="сроки",
        methodologist_group="osago_team",
        status=TaskStatus.ANSWERED,
        question="Срок выплаты ОСАГО?",
        employee_id="emp-001",
        methodologist_answer=_answer(),
    )
    d.update(kw)
    return Task(**d)


@pytest.fixture(autouse=True)
def clean_data():
    reset_config_cache()
    os.environ["KNOWLEDGE_MOCK_MODE"] = "true"
    os.environ["RETRIEVAL_MOCK_MODE"] = "true"
    data = get_data_dir()
    for name in ("tasks.json", "knowledge.json"):
        path = data / name
        if path.exists():
            path.unlink()
        path.write_text("[]", encoding="utf-8")
    log_path = get_logs_dir() / "agent_runs.jsonl"
    if log_path.exists():
        log_path.unlink()
    actions = get_logs_dir() / "user_actions.jsonl"
    if actions.exists():
        actions.unlink()
    yield
    reset_config_cache()
    if "KNOWLEDGE_MOCK_MODE" in os.environ:
        del os.environ["KNOWLEDGE_MOCK_MODE"]


@pytest.fixture
def answered_task():
    task = _answered_task()

    def mutator(tasks):
        tasks.append(task)
        return task

    mutate_tasks(mutator)
    return task


@pytest.fixture
def kb_service():
    return KnowledgeBaseService()


@pytest.fixture
def meth_user():
    from app.auth.service import get_user_by_id
    return get_user_by_id("meth-001")


class TestKnowledgeAgent:
    def test_process_create_new(self, answered_task):
        output = process_knowledge(
            KnowledgeAgentInput(
                task_id=answered_task.id,
                question=answered_task.question,
                insurance_type="osago",
                topic="сроки",
                methodologist_answer=answered_task.methodologist_answer,
                author_id="meth-001",
            ),
            mock_mode=True,
        )
        assert output.candidate_title
        assert output.recommended_action

    def test_duplicate_candidate(self):
        score = keyword_similarity(
            "Экспертное знание: сроки ОСАГО",
            "Экспертное знание: сроки ОСАГО по практике",
        )
        assert score > 0.2

    def test_agent_run(self, answered_task):
        result = KnowledgeAgentService().run(
            "meth-001", KnowledgeRunRequest(task_id=answered_task.id)
        )
        assert result.result.candidate_text
        assert result.mock_mode is True


class TestKnowledgeDraft:
    def test_create_draft_from_task(self, answered_task, kb_service, meth_user):
        draft, output = kb_service.create_draft_from_task(meth_user, answered_task.id)
        assert draft.status == KnowledgeStatus.DRAFT
        assert draft.source_task_id == answered_task.id
        assert output.candidate_title

    def test_task_without_answer_forbidden(self, kb_service, meth_user):
        task = _answered_task(methodologist_answer=None)

        def mutator(tasks):
            tasks.append(task)
            return task

        mutate_tasks(mutator)
        with pytest.raises(EmptyMethodologistAnswerError):
            kb_service.create_draft_from_task(meth_user, task.id)

    def test_api_create_draft(self, answered_task):
        token = _login("meth-001")
        r = client.post(
            f"/api/knowledge/drafts/from-task/{answered_task.id}",
            headers={SESSION: token},
        )
        assert r.status_code == 200
        assert r.json()["knowledge"]["status"] == "draft"


class TestKnowledgeWorkflow:
    def test_submit_approve(self, answered_task, kb_service, meth_user):
        draft, _ = kb_service.create_draft_from_task(meth_user, answered_task.id)
        kb_service.submit(meth_user, draft.id)
        approved = kb_service.approve(meth_user, draft.id, KnowledgeApproveRequest())
        assert approved.status == KnowledgeStatus.ACTIVE

    def test_reject(self, answered_task, kb_service, meth_user):
        draft, _ = kb_service.create_draft_from_task(meth_user, answered_task.id)
        rejected = kb_service.reject(meth_user, draft.id)
        assert rejected.status == KnowledgeStatus.REJECTED

    def test_new_version(self, answered_task, kb_service, meth_user):
        draft, _ = kb_service.create_draft_from_task(meth_user, answered_task.id)
        kb_service.approve(meth_user, draft.id, KnowledgeApproveRequest())
        new_v = kb_service.new_version(
            meth_user, draft.id, KnowledgeUpdateRequest(text="Обновлённый текст")
        )
        assert new_v.version == "1.1"
        old = kb_service.get_item(meth_user, draft.id)
        assert old.status == KnowledgeStatus.ARCHIVED

    def test_effective_filter(self, kb_service):
        from app.auth.service import get_user_by_id
        admin = get_user_by_id("admin-001")
        items = kb_service.list_items(admin, KnowledgeListFilters(effective_on="2026-07-16"))
        assert isinstance(items, list)


class TestKnowledgeAccess:
    def test_methodologist_access(self, answered_task):
        token = _login("meth-001")
        client.post(f"/api/knowledge/drafts/from-task/{answered_task.id}", headers={SESSION: token})
        r = client.get("/api/knowledge", headers={SESSION: token})
        assert r.status_code == 200

    def test_config_no_secrets(self):
        token = _login("admin-001")
        r = client.get("/api/agents/knowledge/config", headers={SESSION: token})
        assert r.status_code == 200
        assert "sk-" not in r.text


class TestLogging:
    def test_agent_log(self, answered_task):
        KnowledgeAgentService().run("meth-001", KnowledgeRunRequest(task_id=answered_task.id))
        last = json.loads((get_logs_dir() / "agent_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])
        assert last["agent_id"] == "knowledge"

    def test_audit_log(self, answered_task, kb_service, meth_user):
        kb_service.create_draft_from_task(meth_user, answered_task.id)
        path = get_logs_dir() / "user_actions.jsonl"
        assert path.exists()
        assert "create_draft" in path.read_text(encoding="utf-8")
