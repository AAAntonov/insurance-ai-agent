from pydantic import BaseModel, Field

from app.agents.answer.schemas import AnswerAgentOutput, Citation
from app.agents.citation.enums import CitationValidationStatus, ClaimValidationStatus
from app.retrieval.models import RetrievalAgentOutput, SourceType


class ValidatedCitationItem(BaseModel):
    citation_id: str
    validation_status: CitationValidationStatus
    issues: list[str] = Field(default_factory=list)
    citation: Citation
    display_label: str = ""


class ClaimValidationItem(BaseModel):
    claim_id: str
    status: ClaimValidationStatus
    source_ids: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class EnrichedCitationDisplay(BaseModel):
    citation_id: str
    source_type: SourceType
    title: str
    version: str
    page: int | None = None
    section: str | None = None
    article: str | None = None
    paragraph: str | None = None
    quoted_fragment: str
    file_path: str | None = None
    author_id: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    linked_document_id: str | None = None
    validation_status: CitationValidationStatus
    display_label: str


class CitationAgentInput(BaseModel):
    question_id: str | None = None
    user_id: str
    question: str = Field(min_length=1)
    insurance_type: str
    answer_result: AnswerAgentOutput
    retrieval_result: RetrievalAgentOutput


class CitationAgentOutput(BaseModel):
    validation_status: CitationValidationStatus
    insurance_type: str
    validated_citations: list[ValidatedCitationItem] = Field(default_factory=list)
    claim_validations: list[ClaimValidationItem] = Field(default_factory=list)
    enriched_citations: list[EnrichedCitationDisplay] = Field(default_factory=list)
    verified_citations_count: int = 0
    partial_citations_count: int = 0
    invalid_citations_count: int = 0
    needs_methodologist: bool = False
    warnings: list[str] = Field(default_factory=list)
    summary: str = ""


class CitationRunRequest(BaseModel):
    question: str = Field(min_length=1)
    insurance_type: str
    answer_result: AnswerAgentOutput
    retrieval_result: RetrievalAgentOutput
    question_id: str | None = None


class CitationRunResponse(BaseModel):
    result: CitationAgentOutput
    run_id: str
    duration_ms: int
    model_id: str
    prompt_version: str
    mock_mode: bool
    timestamp: str


class CitationConfigResponse(BaseModel):
    agent_id: str = "citation"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    mock_mode: bool
    require_fragment_match: bool
    require_metadata_match: bool
    min_valid_citations_for_valid: int


class CitationPreviewRequest(BaseModel):
    question: str = Field(min_length=1)
    conversation_context: str = ""


class CitationPreviewResponse(BaseModel):
    router_result: dict | None = None
    retrieval_result: dict | None = None
    answer_result: dict | None = None
    citation_result: dict | None = None
    router_run_id: str | None = None
    retrieval_run_id: str | None = None
    answer_run_id: str | None = None
    citation_run_id: str | None = None
    duration_ms: int
    timestamp: str
    preview_status: str
    message: str | None = None
