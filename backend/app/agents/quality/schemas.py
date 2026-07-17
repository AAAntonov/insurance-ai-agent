from pydantic import BaseModel, Field

from app.agents.answer.schemas import AnswerAgentOutput
from app.agents.citation.schemas import CitationAgentOutput
from app.agents.quality.enums import CheckStatus, QualityDecision, QualityStatus
from app.agents.router.schemas import RouterAgentOutput
from app.retrieval.models import RetrievalAgentOutput


class AttemptCounters(BaseModel):
    retrieval_attempts: int = Field(default=1, ge=0)
    answer_attempts: int = Field(default=1, ge=0)
    citation_attempts: int = Field(default=1, ge=0)


class ScorecardItem(BaseModel):
    status: CheckStatus
    reason: str
    weight: float = Field(ge=0.0)
    numeric_score: float | None = Field(default=None, ge=0.0, le=1.0)


class Scorecard(BaseModel):
    routing_correctness: ScorecardItem
    evidence_sufficiency: ScorecardItem
    answer_relevance: ScorecardItem
    answer_completeness: ScorecardItem
    citation_validity: ScorecardItem
    source_freshness: ScorecardItem
    consistency: ScorecardItem
    safety: ScorecardItem


class QualityIssue(BaseModel):
    code: str
    message: str
    severity: CheckStatus = CheckStatus.WARNING


class QualityAgentInput(BaseModel):
    question_id: str | None = None
    user_id: str
    question: str = Field(min_length=1)
    router_result: RouterAgentOutput
    retrieval_result: RetrievalAgentOutput
    answer_result: AnswerAgentOutput
    citation_result: CitationAgentOutput
    attempt_counters: AttemptCounters = Field(default_factory=AttemptCounters)
    max_attempts: int | None = None
    context_metadata: dict = Field(default_factory=dict)


class QualityAgentOutput(BaseModel):
    decision: QualityDecision
    quality_status: QualityStatus
    scorecard: Scorecard
    issues: list[QualityIssue] = Field(default_factory=list)
    retry_target: str | None = None
    retry_reason: str | None = None
    needs_methodologist: bool = False
    methodologist_group: str | None = None
    clarification_question: str | None = None
    user_message: str = ""
    warnings: list[str] = Field(default_factory=list)


class QualityRunRequest(BaseModel):
    question: str = Field(min_length=1)
    router_result: RouterAgentOutput
    retrieval_result: RetrievalAgentOutput
    answer_result: AnswerAgentOutput
    citation_result: CitationAgentOutput
    question_id: str | None = None
    attempt_counters: AttemptCounters = Field(default_factory=AttemptCounters)
    max_attempts: int | None = None
    context_metadata: dict = Field(default_factory=dict)


class QualityRunResponse(BaseModel):
    result: QualityAgentOutput
    run_id: str
    duration_ms: int
    model_id: str
    prompt_version: str
    mock_mode: bool
    timestamp: str


class QualityConfigResponse(BaseModel):
    agent_id: str = "quality"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    mock_mode: bool
    max_retrieval_attempts: int
    max_answer_attempts: int
    max_citation_attempts: int
    allow_partial_citations: bool
    fallback_methodologist_group: str


class QualityPreviewRequest(BaseModel):
    question: str = Field(min_length=1)
    conversation_context: str = ""


class QualityPreviewResponse(BaseModel):
    router_result: dict | None = None
    retrieval_result: dict | None = None
    answer_result: dict | None = None
    citation_result: dict | None = None
    quality_result: dict | None = None
    router_run_id: str | None = None
    retrieval_run_id: str | None = None
    answer_run_id: str | None = None
    citation_run_id: str | None = None
    quality_run_id: str | None = None
    duration_ms: int
    timestamp: str
    preview_status: str
    decision: str | None = None
    message: str | None = None
