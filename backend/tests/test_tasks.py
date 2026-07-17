import json
import os
import shutil
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.agents.answer.enums import AnswerStatus
from app.agents.answer.schemas import AnswerAgentOutput, Citation
from app.agents.citation.enums import CitationValidationStatus
from app.agents.citation.schemas import CitationAgentOutput
from app.agents.quality.enums import QualityDecision, QualityStatus
from app.agents.quality.schemas import QualityAgentOutput, Scorecard, ScorecardItem
from app.agents.quality.enums import CheckStatus
from app.agents.router.enums import RouteType, RoutingConfidence
from app.agents.router.schemas import RouterAgentOutput
from app.auth.models import UserRole
from app.core.config.loader import reset_config_cache
from app.core.paths import get_data_dir, get_logs_dir, get_project_root
from app.main import app
from app.retrieval.models import RetrievalAgentOutput, RetrievalSource, SearchMode, SourceType
from app.services.question_service import get_question_by_id
from app.storage.exceptions import ConcurrentWriteError
from app.storage.json_store import atomic_write_json, file_lock, write_json
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.exceptions import EmptyAnswerError, TaskWrongGroupError
from app.tasks.schemas import (
    AssignTaskRequest,
    ClarificationRequest,
    ClarificationResponseRequest,
    CloseTaskRequest,
    DraftAnswerRequest,
    FromQualityRequest,
    SubmitAnswerRequest,
    TaskListFilters,
)
from app.tasks.service import TaskService
from app.tasks.store import load_tasks, save_tasks
from app.tasks.transitions import can_transition

client = TestClient(app)
SESSION = "X-Session-Token"


def _login(user_id: str) -> str:
    return client.post("/api/auth/login", json={"user_id": user_id}).json()["session_token"]


def _router(**kw) -> RouterAgentOutput:
    d = dict(
        insurance_type="osago",
        topic="ОСАГО",
        route=RouteType.RETRIEVAL,
        methodologist_group="osago_team",
        requires_documents=True,
        routing_confidence=RoutingConfidence.HIGH,
        reasoning_summary="ok",
    )
    d.update(kw)
    return RouterAgentOutput(**d)


def _retrieval(**kw) -> RetrievalAgentOutput:
    src = RetrievalSource(
        source_id="doc-1",
        source_type=SourceType.DOCUMENT,
        title="T",
        document_id="doc-1",
        insurance_type="osago",
        text="text",
        score=0.9,
        version="1.0",
        status="active",
    )
    d = dict(
        query="q",
        insurance_type="osago",
        sources=[src],
        total_candidates=1,
        returned_count=1,
        search_mode=SearchMode.HYBRID,
        sufficient_evidence=False,
        evidence_summary="insufficient",
    )
    d.update(kw)
    return RetrievalAgentOutput(**d)


def _answer(**kw) -> AnswerAgentOutput:
    d = dict(
        answer="AI answer",
        short_answer="Short",
        status=AnswerStatus.INSUFFICIENT_EVIDENCE,
        insurance_type="osago",
        topic="ОСАГО",
        citations=[],
        used_source_ids=["doc-1"],
    )
    d.update(kw)
    return AnswerAgentOutput(**d)


def _citation(**kw) -> CitationAgentOutput:
    d = dict(
        validation_status=CitationValidationStatus.INVALID,
        insurance_type="osago",
        verified_citations_count=0,
        invalid_citations_count=1,
    )
    d.update(kw)
    return CitationAgentOutput(**d)


def _quality(**kw) -> QualityAgentOutput:
    item = ScorecardItem(status=CheckStatus.FAIL, reason="x", weight=0.1)
    scorecard = Scorecard(
        routing_correctness=item,
        evidence_sufficiency=item,
        answer_relevance=item,
        answer_completeness=item,
        citation_validity=item,
        source_freshness=item,
        consistency=item,
        safety=item,
    )
    d = dict(
        decision=QualityDecision.ESCALATE_METHODOLOGIST,
        quality_status=QualityStatus.FAILED,
        scorecard=scorecard,
        needs_methodologist=True,
        methodologist_group="osago_team",
        user_message="escalated",
        retry_reason="not enough evidence",
    )
    d.update(kw)
    return QualityAgentOutput(**d)


def _from_quality(**kw) -> FromQualityRequest:
    d = dict(
        question_id="q_test_001",
        employee_id="emp-001",
        question="Срок выплаты ОСАГО",
        router_result=_router(),
        retrieval_result=_retrieval(),
        answer_result=_answer(),
        citation_result=_citation(),
        quality_result=_quality(),
    )
    d.update(kw)
    return FromQualityRequest(**d)


@pytest.fixture(autouse=True)
def clean_data():
    reset_config_cache()
    data = get_data_dir()
    for name in ("tasks.json", "questions.json"):
        path = data / name
        if path.exists():
            path.unlink()
        path.write_text("[]", encoding="utf-8")
    log_path = get_logs_dir() / "user_actions.jsonl"
    if log_path.exists():
        log_path.unlink()
    yield
    reset_config_cache()


@pytest.fixture
def service():
    return TaskService()


@pytest.fixture
def admin_user():
    from app.auth.service import get_user_by_id
    return get_user_by_id("admin-001")


@pytest.fixture
def meth_user():
    from app.auth.service import get_user_by_id
    return get_user_by_id("meth-001")


@pytest.fixture
def emp_user():
    from app.auth.service import get_user_by_id
    return get_user_by_id("emp-001")


class TestTaskCreation:
    def test_create_from_escalation(self, service, admin_user):
        result = service.create_from_quality(admin_user, _from_quality())
        assert result.created
        assert result.task
        assert result.task.status == TaskStatus.NEW
        assert result.task.methodologist_group == "osago_team"
        assert result.task.insurance_type == "osago"

    def test_no_task_for_deliver_answer(self, service, admin_user):
        req = _from_quality(quality_result=_quality(decision=QualityDecision.DELIVER_ANSWER))
        result = service.create_from_quality(admin_user, req)
        assert result.skipped
        assert len(load_tasks()) == 0

    def test_no_duplicate_open_task(self, service, admin_user):
        req = _from_quality()
        service.create_from_quality(admin_user, req)
        result = service.create_from_quality(admin_user, req)
        assert result.updated
        assert len(load_tasks()) == 1

    def test_from_quality_api(self):
        token = _login("admin-001")
        r = client.post(
            "/api/tasks/from-quality",
            headers={SESSION: token},
            json=_from_quality().model_dump(mode="json"),
        )
        assert r.status_code == 200
        assert r.json()["created"] is True


class TestAccess:
    def test_employee_cannot_list_tasks(self):
        token = _login("emp-001")
        r = client.get("/api/tasks", headers={SESSION: token})
        assert r.status_code == 403

    def test_methodologist_sees_own_group(self, service, admin_user, meth_user):
        service.create_from_quality(admin_user, _from_quality())
        service.create_from_quality(
            admin_user,
            _from_quality(
                question_id="q_kasko",
                router_result=_router(insurance_type="kasko", methodologist_group="kasko_team", topic="КАСКО"),
                retrieval_result=_retrieval(insurance_type="kasko"),
                answer_result=_answer(insurance_type="kasko", topic="КАСКО"),
                citation_result=_citation(insurance_type="kasko"),
                quality_result=_quality(methodologist_group="kasko_team"),
            ),
        )
        tasks = service.list_tasks(meth_user, TaskListFilters()).tasks
        assert len(tasks) == 1
        assert tasks[0].insurance_type == "osago"

    def test_admin_sees_all(self, service, admin_user):
        service.create_from_quality(admin_user, _from_quality())
        service.create_from_quality(
            admin_user,
            _from_quality(
                question_id="q2",
                router_result=_router(insurance_type="kasko", methodologist_group="kasko_team"),
                retrieval_result=_retrieval(insurance_type="kasko"),
                answer_result=_answer(insurance_type="kasko"),
                citation_result=_citation(insurance_type="kasko"),
                quality_result=_quality(methodologist_group="kasko_team"),
            ),
        )
        assert len(service.list_tasks(admin_user, TaskListFilters()).tasks) == 2


class TestClaimReleaseAssign:
    def test_claim_task(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        claimed = service.claim_task(meth_user, task.id)
        assert claimed.status == TaskStatus.IN_PROGRESS
        assert claimed.assigned_to == "meth-001"

    def test_double_claim_fails(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        from app.auth.service import get_user_by_id
        from app.tasks.exceptions import TaskAlreadyClaimedError
        other = get_user_by_id("meth-003")
        with pytest.raises(TaskAlreadyClaimedError):
            service.claim_task(other, task.id)

    def test_claim_wrong_group(self, service, admin_user):
        from app.auth.service import get_user_by_id
        task = service.create_from_quality(
            admin_user,
            _from_quality(
                router_result=_router(insurance_type="kasko", methodologist_group="kasko_team"),
                retrieval_result=_retrieval(insurance_type="kasko"),
                answer_result=_answer(insurance_type="kasko"),
                citation_result=_citation(insurance_type="kasko"),
                quality_result=_quality(methodologist_group="kasko_team"),
            ),
        ).task
        meth_osago = get_user_by_id("meth-001")
        with pytest.raises(TaskWrongGroupError):
            service.claim_task(meth_osago, task.id)

    def test_release(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        released = service.release_task(meth_user, task.id)
        assert released.assigned_to is None
        assert released.status == TaskStatus.NEW

    def test_admin_assign(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        assigned = service.assign_task(admin_user, task.id, AssignTaskRequest(methodologist_id="meth-001"))
        assert assigned.assigned_to == "meth-001"
        assert assigned.status == TaskStatus.ASSIGNED


class TestStatusTransitions:
    def test_allowed_transitions(self):
        assert can_transition(TaskStatus.NEW, TaskStatus.IN_PROGRESS, user_role=UserRole.METHODOLOGIST)
        assert can_transition(TaskStatus.IN_PROGRESS, TaskStatus.ANSWERED, user_role=UserRole.METHODOLOGIST)

    def test_forbidden_transition(self):
        assert not can_transition(TaskStatus.NEW, TaskStatus.CLOSED, user_role=UserRole.METHODOLOGIST)

    def test_cancel_admin_only(self):
        assert can_transition(TaskStatus.NEW, TaskStatus.CANCELLED, user_role=UserRole.ADMIN)
        assert not can_transition(TaskStatus.NEW, TaskStatus.CANCELLED, user_role=UserRole.METHODOLOGIST)


class TestAnswerFlow:
    def test_draft_and_answer(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        service.save_draft(
            meth_user,
            task.id,
            DraftAnswerRequest(answer="draft", short_answer="d"),
        )
        answered = service.submit_answer(
            meth_user,
            task.id,
            SubmitAnswerRequest(answer="Final answer", short_answer="Final"),
        )
        assert answered.status == TaskStatus.ANSWERED
        q = get_question_by_id("q_test_001")
        assert q["final_answer_type"] == "methodologist"
        assert q["final_answer"] == "Final answer"

    def test_empty_answer_rejected(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        with pytest.raises(EmptyAnswerError):
            service.submit_answer(
                meth_user,
                task.id,
                SubmitAnswerRequest(answer="  ", short_answer="  "),
            )


class TestClarification:
    def test_request_and_response(self, service, admin_user, meth_user, emp_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        updated = service.request_clarification(
            meth_user,
            task.id,
            ClarificationRequest(clarification_question="Уточните дату ДТП"),
        )
        assert updated.status == TaskStatus.WAITING_FOR_CLARIFICATION
        responded = service.submit_clarification_response(
            emp_user,
            task.id,
            ClarificationResponseRequest(clarification_response="15.03.2025"),
        )
        assert responded.status == TaskStatus.IN_PROGRESS
        assert responded.clarification_response == "15.03.2025"


class TestCloseAndSla:
    def test_close_task(self, service, admin_user, meth_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        service.claim_task(meth_user, task.id)
        service.submit_answer(meth_user, task.id, SubmitAnswerRequest(answer="A", short_answer="S"))
        closed = service.close_task(admin_user, task.id, CloseTaskRequest())
        assert closed.status == TaskStatus.CLOSED

    def test_sla_calculation(self, service, admin_user):
        task = service.create_from_quality(admin_user, _from_quality(priority=TaskPriority.CRITICAL)).task
        assert task.due_at is not None
        sla = service.compute_sla_status(task)
        assert sla.status in ("on_time", "due_soon", "overdue")

    def test_overdue_status(self, service, admin_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        task.due_at = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
        assert service.compute_sla_status(task).status == "overdue"


class TestAuditAndStorage:
    def test_audit_log_written(self, service, admin_user):
        service.create_from_quality(admin_user, _from_quality())
        log_path = get_logs_dir() / "user_actions.jsonl"
        assert log_path.exists()
        record = json.loads(log_path.read_text(encoding="utf-8").strip().splitlines()[0])
        assert record["action"] == "task_created"
        assert "sk-" not in json.dumps(record)

    def test_atomic_write_with_backup(self):
        path = get_data_dir() / "tasks.json"
        atomic_write_json(path, [{"id": "t1"}])
        write_json(path, [{"id": "t2"}])
        backups = list(get_data_dir().glob("tasks.*.bak.json"))
        assert len(backups) >= 1
        assert json.loads(path.read_text(encoding="utf-8"))[0]["id"] == "t2"

    def test_file_lock_conflict(self):
        path = get_data_dir() / "tasks.json"
        path.write_text("[]", encoding="utf-8")
        with file_lock(path):
            with pytest.raises(ConcurrentWriteError):
                with file_lock(path, timeout=0.1):
                    pass


class TestQuestionsAPI:
    def test_my_questions(self, service, admin_user):
        service.create_from_quality(admin_user, _from_quality())
        token = _login("emp-001")
        r = client.get("/api/questions/my", headers={SESSION: token})
        assert r.status_code == 200
        assert len(r.json()) >= 1

    def test_final_answer(self, service, admin_user, meth_user):
        service.create_from_quality(admin_user, _from_quality())
        task = load_tasks()[0]
        service.claim_task(meth_user, task.id)
        service.submit_answer(meth_user, task.id, SubmitAnswerRequest(answer="A", short_answer="S"))
        token = _login("emp-001")
        r = client.get("/api/questions/q_test_001/final-answer", headers={SESSION: token})
        assert r.status_code == 200
        assert r.json()["source"] == "methodologist"

    def test_history_access(self, service, admin_user):
        task = service.create_from_quality(admin_user, _from_quality()).task
        token = _login("admin-001")
        r = client.get(f"/api/tasks/{task.id}/history", headers={SESSION: token})
        assert r.status_code == 200
        assert len(r.json()["audit_log"]) >= 1
