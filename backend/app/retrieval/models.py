from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    DOCUMENT = "document"
    KNOWLEDGE = "knowledge"


class SearchMode(StrEnum):
    SEMANTIC = "semantic"
    KEYWORD = "keyword"
    HYBRID = "hybrid"


class DocumentRecord(BaseModel):
    id: str
    title: str
    insurance_types: list[str]
    file_path: str
    file_type: str
    version: str = "1.0"
    status: str = "active"
    effective_from: str | None = None
    effective_to: str | None = None
    uploaded_at: str | None = None
    updated_at: str | None = None
    file_hash: str | None = None
    indexed_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeRecord(BaseModel):
    id: str
    title: str
    text: str
    insurance_types: list[str]
    topic: str = ""
    source_task_id: str | None = None
    source_document_id: str | None = None
    article: str | None = None
    paragraph: str | None = None
    version: str = "1.0"
    status: str = "active"
    effective_from: str | None = None
    effective_to: str | None = None
    author_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChunkRecord(BaseModel):
    chunk_id: str
    source_id: str
    source_type: SourceType
    title: str
    insurance_type: str
    text: str
    page: int | None = None
    section: str | None = None
    article: str | None = None
    paragraph: str | None = None
    version: str = "1.0"
    effective_from: str | None = None
    effective_to: str | None = None
    status: str = "active"
    file_path: str | None = None
    file_hash: str | None = None
    chunk_index: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievalSource(BaseModel):
    source_id: str
    source_type: SourceType
    title: str
    document_id: str | None = None
    knowledge_id: str | None = None
    insurance_type: str
    section: str | None = None
    article: str | None = None
    paragraph: str | None = None
    page: int | None = None
    text: str
    score: float
    version: str = "1.0"
    effective_from: str | None = None
    effective_to: str | None = None
    status: str = "active"
    file_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievalFilters(BaseModel):
    document_id: str | None = None
    knowledge_id: str | None = None
    version: str | None = None
    status: str | None = "active"
    as_of_date: date | None = None


class RetrievalAgentInput(BaseModel):
    question_id: str | None = None
    user_id: str
    question: str = Field(min_length=1)
    insurance_type: str
    topic: str = ""
    route: str = "retrieval"
    max_results: int | None = None
    source_types: list[SourceType] = Field(
        default_factory=lambda: [SourceType.DOCUMENT, SourceType.KNOWLEDGE]
    )
    filters: RetrievalFilters = Field(default_factory=RetrievalFilters)


class RetrievalAgentOutput(BaseModel):
    query: str
    insurance_type: str
    sources: list[RetrievalSource]
    total_candidates: int
    returned_count: int
    search_mode: SearchMode
    sufficient_evidence: bool
    evidence_summary: str
    warnings: list[str] = Field(default_factory=list)


class IndexManifest(BaseModel):
    index_version: str
    indexed_at: str | None = None
    document_count: int = 0
    knowledge_count: int = 0
    chunk_count: int = 0
    errors: list[str] = Field(default_factory=list)


class IndexStatusResponse(BaseModel):
    index_version: str | None = None
    indexed_at: str | None = None
    document_count: int = 0
    knowledge_count: int = 0
    chunk_count: int = 0
    errors: list[str] = Field(default_factory=list)
    index_exists: bool = False
    mock_mode: bool = False
