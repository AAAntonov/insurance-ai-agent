from pydantic import BaseModel, Field

from app.agents.answer.enums import AnswerStatus, ClaimSeverity
from app.retrieval.models import RetrievalAgentOutput, RetrievalSource, SourceType


class UnsupportedClaim(BaseModel):
    claim: str
    reason: str
    severity: ClaimSeverity = ClaimSeverity.MEDIUM


class Citation(BaseModel):
    citation_id: str
    source_id: str
    source_type: SourceType
    title: str
    document_id: str | None = None
    knowledge_id: str | None = None
    page: int | None = None
    section: str | None = None
    article: str | None = None
    paragraph: str | None = None
    version: str = "1.0"
    effective_from: str | None = None
    effective_to: str | None = None
    quoted_fragment: str
    claim_ids: list[str] = Field(default_factory=list)


class AnswerAgentInput(BaseModel):
    question_id: str | None = None
    user_id: str
    question: str = Field(min_length=1)
    insurance_type: str
    topic: str = ""
    conversation_context: str = ""
    retrieval_result: RetrievalAgentOutput
    response_language: str = "ru"
    response_style: str = "professional"


class AnswerLLMOutput(BaseModel):
    """Структурированный ответ модели до пост-обработки."""

    answer: str
    short_answer: str
    status: AnswerStatus
    topic: str = ""
    citations: list[Citation] = Field(default_factory=list)
    used_source_ids: list[str] = Field(default_factory=list)
    unsupported_claims: list[UnsupportedClaim] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    needs_methodologist: bool = False
    follow_up_question: str | None = None
    warnings: list[str] = Field(default_factory=list)


class AnswerAgentOutput(BaseModel):
    answer: str
    short_answer: str
    status: AnswerStatus
    insurance_type: str
    topic: str
    citations: list[Citation] = Field(default_factory=list)
    used_source_ids: list[str] = Field(default_factory=list)
    unsupported_claims: list[UnsupportedClaim] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    needs_methodologist: bool = False
    follow_up_question: str | None = None
    warnings: list[str] = Field(default_factory=list)


class AnswerRunRequest(BaseModel):
    question: str = Field(min_length=1)
    insurance_type: str
    topic: str = ""
    conversation_context: str = ""
    retrieval_result: RetrievalAgentOutput
    question_id: str | None = None
    response_language: str = "ru"
    response_style: str = "professional"
    route: str = "retrieval"


class AnswerRunResponse(BaseModel):
    result: AnswerAgentOutput
    run_id: str
    duration_ms: int
    model_id: str
    prompt_version: str
    mock_mode: bool
    timestamp: str


class AnswerConfigResponse(BaseModel):
    agent_id: str = "answer"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    temperature: float
    timeout_seconds: int
    max_retries: int
    mock_mode: bool
    max_sources: int
    max_conversation_context_chars: int
    max_quoted_fragment_length: int


class AnswerPreviewRequest(BaseModel):
    question: str = Field(min_length=1)
    conversation_context: str = ""


class AnswerPreviewResponse(BaseModel):
    router_result: dict
    retrieval_result: dict | None = None
    answer_result: dict | None = None
    router_run_id: str
    retrieval_run_id: str | None = None
    answer_run_id: str | None = None
    duration_ms: int
    timestamp: str
    preview_status: str
    message: str | None = None
