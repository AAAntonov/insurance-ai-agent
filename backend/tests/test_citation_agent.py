import json
import os
import shutil
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.agents.answer.enums import AnswerStatus
from app.agents.answer.schemas import AnswerAgentOutput, Citation
from app.agents.citation.enums import CitationValidationStatus, ClaimValidationStatus
from app.agents.citation.exceptions import CitationAgentDisabledError, CitationMissingPromptError
from app.agents.citation.schemas import CitationRunRequest
from app.agents.citation.service import CitationAgentService
from app.agents.citation.validator import validate_citations
from app.core.config.loader import reset_config_cache
from app.core.paths import get_logs_dir, get_project_root
from app.main import app
from app.retrieval.index.builder import rebuild_index
from app.retrieval.models import RetrievalAgentOutput, RetrievalSource, SearchMode, SourceType

client = TestClient(app)
SESSION = "X-Session-Token"


def _source(**kwargs) -> RetrievalSource:
    defaults = dict(
        source_id="doc-osago-001_0",
        source_type=SourceType.DOCUMENT,
        title="Тестовые правила ОСАГО",
        document_id="doc-osago-001",
        knowledge_id=None,
        insurance_type="osago",
        paragraph="1.1",
        page=1,
        text="Пункт 1.1. Срок выплаты по ОСАГО составляет до 20 рабочих дней.",
        score=0.9,
        version="1.0",
        effective_from="2024-01-01",
        status="active",
        file_path="documents/osago/test_osago_rules.md",
    )
    defaults.update(kwargs)
    return RetrievalSource(**defaults)


def _citation(**kwargs) -> Citation:
    defaults = dict(
        citation_id="cite-1",
        source_id="doc-osago-001_0",
        source_type=SourceType.DOCUMENT,
        title="Тестовые правила ОСАГО",
        document_id="doc-osago-001",
        quoted_fragment="Срок выплаты по ОСАГО составляет до 20 рабочих дней",
        version="1.0",
        page=1,
        paragraph="1.1",
        claim_ids=["claim-1"],
    )
    defaults.update(kwargs)
    return Citation(**defaults)


def _answer(**kwargs) -> AnswerAgentOutput:
    defaults = dict(
        answer="Ответ",
        short_answer="Кратко",
        status=AnswerStatus.ANSWERED,
        insurance_type="osago",
        topic="ОСАГО",
        citations=[_citation()],
        used_source_ids=["doc-osago-001_0"],
    )
    defaults.update(kwargs)
    return AnswerAgentOutput(**defaults)


def _retrieval(sources=None) -> RetrievalAgentOutput:
    srcs = sources or [_source()]
    return RetrievalAgentOutput(
        query="q",
        insurance_type="osago",
        sources=srcs,
        total_candidates=len(srcs),
        returned_count=len(srcs),
        search_mode=SearchMode.HYBRID,
        sufficient_evidence=True,
        evidence_summary="ok",
    )


def _login(uid: str) -> str:
    return client.post("/api/auth/login", json={"user_id": uid}).json()["session_token"]


def _auth(t: str) -> dict:
    return {SESSION: t}


@pytest.fixture(autouse=True)
def setup_env():
    reset_config_cache()
    os.environ["CITATION_MOCK_MODE"] = "true"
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
    for key in ("CITATION_MOCK_MODE", "ANSWER_MOCK_MODE", "ROUTER_MOCK_MODE", "RETRIEVAL_MOCK_MODE"):
        if key in os.environ:
            del os.environ[key]


@pytest.fixture
def built_index():
    rebuild_index()
    return True


class TestCitationValidator:
    def test_valid_citation(self):
        result = validate_citations(
            citations=[_citation()],
            sources=[_source()],
            insurance_type="osago",
            unsupported_claims_count=0,
            answer_needs_methodologist=False,
        )
        assert result.validation_status == CitationValidationStatus.VALID
        assert result.verified_citations_count == 1
        assert result.claim_validations[0].status == ClaimValidationStatus.VERIFIED

    def test_partial_metadata_mismatch(self):
        from app.core.config import get_config

        get_config().storage.citation.require_metadata_match = True
        result = validate_citations(
            citations=[_citation(page=99)],
            sources=[_source()],
            insurance_type="osago",
            unsupported_claims_count=0,
            answer_needs_methodologist=False,
        )
        assert result.validation_status == CitationValidationStatus.PARTIALLY_VALID
        assert result.partial_citations_count == 1
        get_config().storage.citation.require_metadata_match = False

    def test_invalid_fragment(self):
        result = validate_citations(
            citations=[_citation(quoted_fragment="полностью выдуманный текст")],
            sources=[_source()],
            insurance_type="osago",
            unsupported_claims_count=0,
            answer_needs_methodologist=False,
        )
        assert result.validation_status == CitationValidationStatus.INVALID
        assert result.invalid_citations_count == 1

    def test_invalid_unknown_source(self):
        result = validate_citations(
            citations=[_citation(source_id="missing")],
            sources=[_source()],
            insurance_type="osago",
            unsupported_claims_count=0,
            answer_needs_methodologist=False,
        )
        assert result.invalid_citations_count == 1

    def test_knowledge_source(self):
        src = _source(
            source_id="know-1",
            source_type=SourceType.KNOWLEDGE,
            title="Экспертное знание",
            document_id=None,
            knowledge_id="know-osago-001",
            text="По практике срок может быть продлён.",
        )
        cite = _citation(
            source_id="know-1",
            source_type=SourceType.KNOWLEDGE,
            knowledge_id="know-osago-001",
            document_id=None,
            title="Экспертное знание",
            quoted_fragment="срок может быть продлён",
        )
        result = validate_citations(
            citations=[cite],
            sources=[src],
            insurance_type="osago",
            unsupported_claims_count=0,
            answer_needs_methodologist=False,
        )
        assert result.enriched_citations[0].source_type == SourceType.KNOWLEDGE
        assert "методолог" in result.enriched_citations[0].display_label.lower()


class TestCitationService:
    def test_run_valid(self):
        service = CitationAgentService()
        result = service.run(
            "emp-001",
            CitationRunRequest(
                question="Срок ОСАГО",
                insurance_type="osago",
                answer_result=_answer(),
                retrieval_result=_retrieval(),
            ),
        )
        assert result.result.validation_status == CitationValidationStatus.VALID
        assert result.mock_mode is True

    def test_skip_non_answered(self):
        service = CitationAgentService()
        result = service.run(
            "emp-001",
            CitationRunRequest(
                question="Срок ОСАГО",
                insurance_type="osago",
                answer_result=_answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, citations=[]),
                retrieval_result=_retrieval(),
            ),
        )
        assert result.result.validation_status == CitationValidationStatus.INVALID


class TestCitationAPI:
    def test_employee_endpoint(self):
        token = _login("emp-001")
        r = client.post(
            "/api/agents/citation/run",
            headers=_auth(token),
            json={
                "question": "Срок ОСАГО",
                "insurance_type": "osago",
                "answer_result": _answer().model_dump(mode="json"),
                "retrieval_result": _retrieval().model_dump(mode="json"),
            },
        )
        assert r.status_code == 200

    def test_config_no_secrets(self):
        token = _login("meth-001")
        r = client.get("/api/agents/citation/config", headers=_auth(token))
        assert r.status_code == 200
        assert "sk-" not in r.text

    def test_logging(self):
        token = _login("admin-001")
        client.post(
            "/api/agents/citation/run",
            headers=_auth(token),
            json={
                "question": "Срок ОСАГО",
                "insurance_type": "osago",
                "answer_result": _answer().model_dump(mode="json"),
                "retrieval_result": _retrieval().model_dump(mode="json"),
                "question_id": "q-cit-1",
            },
        )
        last = json.loads((get_logs_dir() / "agent_runs.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])
        assert last["agent_id"] == "citation"
        assert last["question_id"] == "q-cit-1"


class TestCitationConfigErrors:
    def test_disabled_agent(self):
        from app.core.config import get_config

        config = get_config()
        config.agents.agents["citation"].enabled = False
        service = CitationAgentService()
        with pytest.raises(CitationAgentDisabledError):
            service.run(
                "emp-001",
                CitationRunRequest(
                    question="x",
                    insurance_type="osago",
                    answer_result=_answer(),
                    retrieval_result=_retrieval(),
                ),
            )
        config.agents.agents["citation"].enabled = True

    def test_missing_prompt(self):
        service = CitationAgentService()
        with patch.object(
            CitationAgentService,
            "_load_prompt",
            side_effect=CitationMissingPromptError("missing"),
        ):
            with pytest.raises(CitationMissingPromptError):
                service.run(
                    "emp-001",
                    CitationRunRequest(
                        question="x",
                        insurance_type="osago",
                        answer_result=_answer(),
                        retrieval_result=_retrieval(),
                    ),
                )


class TestCitationPreview:
    def test_full_pipeline(self, built_index):
        token = _login("emp-001")
        r = client.post(
            "/api/pipeline/citation-preview",
            headers=_auth(token),
            json={"question": "Какой срок выплаты по ОСАГО при ДТП?"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["preview_status"] == "completed"
        assert data["citation_result"]

    def test_router_blocked(self):
        token = _login("emp-001")
        r = client.post(
            "/api/pipeline/citation-preview",
            headers=_auth(token),
            json={"question": "Как оформить страхование жизни?"},
        )
        assert r.json()["preview_status"] == "router_blocked"
