import json
import os
import shutil
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.agents.answer.enums import AnswerStatus
from app.agents.answer.schemas import AnswerAgentOutput, Citation
from app.agents.citation.enums import CitationValidationStatus
from app.agents.citation.schemas import CitationAgentOutput
from app.agents.quality.enums import QualityDecision, QualityStatus
from app.agents.quality.exceptions import (
    QualityAgentDisabledError,
    QualityMissingPromptError,
    QualityUnknownModelError,
)
from app.agents.quality.rules import evaluate_quality
from app.agents.quality.schemas import AttemptCounters, QualityAgentInput, QualityRunRequest
from app.agents.quality.service import QualityAgentService
from app.agents.router.enums import RouteType, RoutingConfidence
from app.agents.router.schemas import RouterAgentOutput
from app.core.config.loader import reset_config_cache
from app.core.paths import get_logs_dir, get_project_root
from app.main import app
from app.retrieval.index.builder import rebuild_index
from app.retrieval.models import RetrievalAgentOutput, RetrievalSource, SearchMode, SourceType

client = TestClient(app)
SESSION = "X-Session-Token"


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
        text="Срок выплаты до 20 дней",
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
        sufficient_evidence=True,
        evidence_summary="ok",
    )
    d.update(kw)
    return RetrievalAgentOutput(**d)


def _answer(**kw) -> AnswerAgentOutput:
    cite = Citation(
        citation_id="c1",
        source_id="doc-1",
        source_type=SourceType.DOCUMENT,
        title="T",
        document_id="doc-1",
        quoted_fragment="Срок выплаты до 20 дней",
        version="1.0",
        claim_ids=["claim-1"],
    )
    d = dict(
        answer="A",
        short_answer="S",
        status=AnswerStatus.ANSWERED,
        insurance_type="osago",
        topic="ОСАГО",
        citations=[cite],
        used_source_ids=["doc-1"],
    )
    d.update(kw)
    return AnswerAgentOutput(**d)


def _citation(**kw) -> CitationAgentOutput:
    d = dict(
        validation_status=CitationValidationStatus.VALID,
        insurance_type="osago",
        verified_citations_count=1,
    )
    d.update(kw)
    return CitationAgentOutput(**d)


def _input(**kw) -> QualityAgentInput:
    d = dict(
        user_id="emp-001",
        question="Срок ОСАГО",
        router_result=_router(),
        retrieval_result=_retrieval(),
        answer_result=_answer(),
        citation_result=_citation(),
        attempt_counters=AttemptCounters(),
    )
    d.update(kw)
    return QualityAgentInput(**d)


@pytest.fixture(autouse=True)
def setup_env():
    reset_config_cache()
    os.environ["QUALITY_MOCK_MODE"] = "true"
    os.environ["ANSWER_MOCK_MODE"] = "true"
    os.environ["ROUTER_MOCK_MODE"] = "true"
    os.environ["RETRIEVAL_MOCK_MODE"] = "true"
    log_path = get_logs_dir() / "agent_runs.jsonl"
    if log_path.exists():
        log_path.unlink()
    idx = get_project_root() / "indexes"
    if idx.exists():
        shutil.rmtree(idx)
    yield
    reset_config_cache()
    for key in ("QUALITY_MOCK_MODE", "ANSWER_MOCK_MODE", "ROUTER_MOCK_MODE", "RETRIEVAL_MOCK_MODE"):
        if key in os.environ:
            del os.environ[key]


@pytest.fixture
def built_index():
    rebuild_index()
    return True


class TestQualityRules:
    def test_deliver_answer(self):
        r = evaluate_quality(_input())
        assert r.decision == QualityDecision.DELIVER_ANSWER
        assert r.quality_status == QualityStatus.PASSED

    def test_ask_clarification_router(self):
        r = evaluate_quality(
            _input(router_result=_router(route=RouteType.CLARIFICATION, clarification_question="ОСАГО или КАСКО?"))
        )
        assert r.decision == QualityDecision.ASK_CLARIFICATION

    def test_unsupported(self):
        r = evaluate_quality(_input(router_result=_router(route=RouteType.UNSUPPORTED, insurance_type=None)))
        assert r.decision == QualityDecision.UNSUPPORTED

    def test_retry_retrieval(self):
        r = evaluate_quality(
            _input(retrieval_result=_retrieval(sufficient_evidence=False, sources=[]))
        )
        assert r.decision == QualityDecision.RETRY_RETRIEVAL
        assert r.retry_target == "retrieval"

    def test_retry_retrieval_max_attempts(self):
        r = evaluate_quality(
            _input(
                retrieval_result=_retrieval(sufficient_evidence=False, sources=[]),
                attempt_counters=AttemptCounters(retrieval_attempts=2),
            )
        )
        assert r.decision == QualityDecision.ESCALATE_METHODOLOGIST

    def test_retry_answer(self):
        r = evaluate_quality(
            _input(citation_result=_citation(validation_status=CitationValidationStatus.INVALID))
        )
        assert r.decision == QualityDecision.RETRY_ANSWER
        assert r.retry_target == "answer"

    def test_retry_answer_max_attempts(self):
        r = evaluate_quality(
            _input(
                citation_result=_citation(validation_status=CitationValidationStatus.INVALID),
                attempt_counters=AttemptCounters(answer_attempts=2),
            )
        )
        assert r.decision == QualityDecision.ESCALATE_METHODOLOGIST

    def test_partially_valid_citation(self):
        r = evaluate_quality(
            _input(citation_result=_citation(validation_status=CitationValidationStatus.PARTIALLY_VALID))
        )
        assert r.decision == QualityDecision.DELIVER_ANSWER
        assert r.quality_status == QualityStatus.PASSED_WITH_WARNINGS

    def test_insufficient_evidence_answer(self):
        r = evaluate_quality(
            _input(answer_result=_answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, citations=[]))
        )
        assert r.decision == QualityDecision.RETRY_RETRIEVAL

    def test_escalate_methodologist_router(self):
        r = evaluate_quality(_input(router_result=_router(route=RouteType.METHODOLOGIST)))
        assert r.decision == QualityDecision.ESCALATE_METHODOLOGIST
        assert r.needs_methodologist

    def test_fallback_methodologist_group(self):
        r = evaluate_quality(
            _input(router_result=_router(methodologist_group="unknown_group_xyz"))
        )
        assert any("fallback" in w.lower() or "неизвестная" in w.lower() for w in r.warnings)

    def test_deterministic_repeatability(self):
        inp = _input()
        r1 = evaluate_quality(inp)
        r2 = evaluate_quality(inp)
        assert r1.decision == r2.decision
        assert r1.quality_status == r2.quality_status


class TestQualityAPI:
    def test_endpoint(self):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        r = client.post(
            "/api/agents/quality/run",
            headers={SESSION: token},
            json={
                "question": "Срок ОСАГО",
                "router_result": _router().model_dump(mode="json"),
                "retrieval_result": _retrieval().model_dump(mode="json"),
                "answer_result": _answer().model_dump(mode="json"),
                "citation_result": _citation().model_dump(mode="json"),
            },
        )
        assert r.status_code == 200
        assert r.json()["result"]["decision"] == "deliver_answer"

    def test_config_no_secrets(self):
        token = client.post("/api/auth/login", json={"user_id": "admin-001"}).json()["session_token"]
        r = client.get("/api/agents/quality/config", headers={SESSION: token})
        assert r.status_code == 200
        assert "sk-" not in r.text

    def test_logging(self):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        client.post(
            "/api/agents/quality/run",
            headers={SESSION: token},
            json={
                "question": "Срок ОСАГО",
                "router_result": _router().model_dump(mode="json"),
                "retrieval_result": _retrieval().model_dump(mode="json"),
                "answer_result": _answer().model_dump(mode="json"),
                "citation_result": _citation().model_dump(mode="json"),
                "question_id": "q-q1",
            },
        )
        last = json.loads((get_logs_dir() / "agent_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])
        assert last["agent_id"] == "quality"
        assert last["decision"] == "deliver_answer"

    def test_disabled_agent(self):
        from app.core.config import get_config

        get_config().agents.agents["quality"].enabled = False
        service = QualityAgentService()
        with pytest.raises(QualityAgentDisabledError):
            service.run(
                "emp-001",
                QualityRunRequest(
                    question="x",
                    router_result=_router(),
                    retrieval_result=_retrieval(),
                    answer_result=_answer(),
                    citation_result=_citation(),
                ),
            )
        get_config().agents.agents["quality"].enabled = True

    def test_missing_prompt(self):
        service = QualityAgentService()
        with patch.object(QualityAgentService, "_load_prompt", side_effect=QualityMissingPromptError("missing")):
            with pytest.raises(QualityMissingPromptError):
                service.run(
                    "emp-001",
                    QualityRunRequest(
                        question="x",
                        router_result=_router(),
                        retrieval_result=_retrieval(),
                        answer_result=_answer(),
                        citation_result=_citation(),
                    ),
                )


class TestQualityService:
    def test_unknown_model(self):
        from app.core.config import get_config

        config = get_config()
        original = config.agents.agents["quality"].model
        config.agents.agents["quality"].model = "nonexistent-model"
        service = QualityAgentService()
        with pytest.raises(QualityUnknownModelError):
            service.run(
                "emp-001",
                QualityRunRequest(
                    question="x",
                    router_result=_router(),
                    retrieval_result=_retrieval(),
                    answer_result=_answer(),
                    citation_result=_citation(),
                ),
            )
        config.agents.agents["quality"].model = original

    def test_mock_mode(self):
        os.environ["QUALITY_MOCK_MODE"] = "true"
        reset_config_cache()
        service = QualityAgentService()
        result = service.run(
            "emp-001",
            QualityRunRequest(
                question="Срок ОСАГО",
                router_result=_router(),
                retrieval_result=_retrieval(),
                answer_result=_answer(),
                citation_result=_citation(),
            ),
        )
        assert result.mock_mode is True

    def test_real_mode_without_api_key(self):
        os.environ["QUALITY_MOCK_MODE"] = "false"
        reset_config_cache()
        if "OPENROUTER_API_KEY" in os.environ:
            del os.environ["OPENROUTER_API_KEY"]
        service = QualityAgentService()
        result = service.run(
            "emp-001",
            QualityRunRequest(
                question="Срок ОСАГО",
                router_result=_router(),
                retrieval_result=_retrieval(),
                answer_result=_answer(),
                citation_result=_citation(),
            ),
        )
        assert result.result.decision == QualityDecision.DELIVER_ANSWER
        os.environ["QUALITY_MOCK_MODE"] = "true"
        reset_config_cache()

    def test_error_logging(self):
        service = QualityAgentService()
        with pytest.raises(QualityAgentDisabledError):
            from app.core.config import get_config

            get_config().agents.agents["quality"].enabled = False
            service.run_with_error_logging(
                "emp-001",
                QualityRunRequest(
                    question="x",
                    router_result=_router(),
                    retrieval_result=_retrieval(),
                    answer_result=_answer(),
                    citation_result=_citation(),
                ),
            )
        get_config().agents.agents["quality"].enabled = True
        last = json.loads((get_logs_dir() / "agent_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])
        assert last["error_type"] == "agent_disabled"


class TestQualityPreview:
    def test_full_preview(self, built_index):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        r = client.post(
            "/api/pipeline/quality-preview",
            headers={SESSION: token},
            json={"question": "Какой срок выплаты по ОСАГО при ДТП?"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["preview_status"] == "completed"
        assert data["quality_result"]
        assert data["decision"]

    def test_preview_unsupported(self):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        r = client.post(
            "/api/pipeline/quality-preview",
            headers={SESSION: token},
            json={"question": "Как оформить страхование жизни?"},
        )
        data = r.json()
        assert data["quality_result"]["result"]["decision"] == "unsupported"

    def test_preview_insufficient_evidence(self, built_index):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        r = client.post(
            "/api/pipeline/quality-preview",
            headers={SESSION: token},
            json={"question": "xyznonexistent123 по ОСАГО"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["decision"] in ("retry_retrieval", "escalate_methodologist")


class TestQualityAccess:
    def _payload(self):
        return {
            "question": "Срок ОСАГО",
            "router_result": _router().model_dump(mode="json"),
            "retrieval_result": _retrieval().model_dump(mode="json"),
            "answer_result": _answer().model_dump(mode="json"),
            "citation_result": _citation().model_dump(mode="json"),
        }

    def test_employee_access(self):
        token = client.post("/api/auth/login", json={"user_id": "emp-001"}).json()["session_token"]
        assert client.post("/api/agents/quality/run", headers={SESSION: token}, json=self._payload()).status_code == 200

    def test_methodologist_access(self):
        token = client.post("/api/auth/login", json={"user_id": "meth-001"}).json()["session_token"]
        assert client.post("/api/agents/quality/run", headers={SESSION: token}, json=self._payload()).status_code == 200

    def test_admin_access(self):
        token = client.post("/api/auth/login", json={"user_id": "admin-001"}).json()["session_token"]
        assert client.post("/api/agents/quality/run", headers={SESSION: token}, json=self._payload()).status_code == 200

    def test_unauthenticated(self):
        assert client.post("/api/agents/quality/run", json=self._payload()).status_code == 401
