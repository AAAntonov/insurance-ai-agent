from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.knowledge.enums import KnowledgeStatus, KnowledgeType, RecommendedAction
from app.knowledge.models import Knowledge
from app.tasks.models import MethodologistAnswer, MethodologistSource


class ExtractedSource(BaseModel):
    source_id: str | None = None
    source_type: str = "document"
    title: str = ""
    document_id: str | None = None
    page: str | None = None
    article: str | None = None
    paragraph: str | None = None


class DuplicateCandidateOut(BaseModel):
    knowledge_id: str
    title: str
    score: float
    reason: str
    version: str
    status: str


class KnowledgeAgentInput(BaseModel):
    task_id: str
    question: str
    insurance_type: str
    topic: str = ""
    methodologist_answer: MethodologistAnswer
    methodologist_sources: list[MethodologistSource] = Field(default_factory=list)
    existing_knowledge_candidates: list[str] = Field(default_factory=list)
    author_id: str


class KnowledgeAgentOutput(BaseModel):
    candidate_title: str
    candidate_text: str
    short_summary: str
    insurance_types: list[str]
    topic: str
    knowledge_type: KnowledgeType
    extracted_sources: list[ExtractedSource] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    duplicate_candidates: list[DuplicateCandidateOut] = Field(default_factory=list)
    recommended_action: RecommendedAction
    target_knowledge_id: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    warnings: list[str] = Field(default_factory=list)
    confidence: float = 0.85


class KnowledgeRunRequest(BaseModel):
    task_id: str
    question: str = ""
    insurance_type: str = ""
    topic: str = ""
    methodologist_answer: MethodologistAnswer | None = None
    methodologist_sources: list[MethodologistSource] = Field(default_factory=list)
    existing_knowledge_candidates: list[str] = Field(default_factory=list)


class KnowledgeRunResponse(BaseModel):
    result: KnowledgeAgentOutput
    run_id: str
    duration_ms: int
    model_id: str
    prompt_version: str
    mock_mode: bool
    timestamp: str


class KnowledgeConfigResponse(BaseModel):
    agent_id: str = "knowledge"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    mock_mode: bool
    duplicate_threshold: float
    merge_threshold: float
    update_threshold: float


class KnowledgeListFilters(BaseModel):
    status: KnowledgeStatus | None = None
    insurance_type: str | None = None
    topic: str | None = None
    knowledge_type: KnowledgeType | None = None
    author_id: str | None = None
    search: str | None = None
    effective_on: str | None = None


class KnowledgeUpdateRequest(BaseModel):
    title: str | None = None
    text: str | None = None
    short_summary: str | None = None
    insurance_types: list[str] | None = None
    topic: str | None = None
    knowledge_type: KnowledgeType | None = None
    source_document_id: str | None = None
    source_ids: list[str] | None = None
    article: str | None = None
    paragraph: str | None = None
    page: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    tags: list[str] | None = None


class KnowledgeMergeRequest(BaseModel):
    source_knowledge_id: str
    comment: str | None = None


class KnowledgeRejectRequest(BaseModel):
    comment: str | None = None


class KnowledgeApproveRequest(BaseModel):
    comment: str | None = None
    edit: KnowledgeUpdateRequest | None = None


class KnowledgeReindexResponse(BaseModel):
    knowledge_id: str
    indexed: bool
    warning: str | None = None
    indexed_at: str | None = None


class KnowledgeVersionsResponse(BaseModel):
    knowledge_id: str
    versions: list[Knowledge]
