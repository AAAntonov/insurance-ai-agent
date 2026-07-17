import hashlib
import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, Field

from app.retrieval.models import RetrievalAgentOutput, RetrievalFilters, SearchMode, SourceType


class RetrievalRunRequest(BaseModel):
    question: str = Field(min_length=1)
    insurance_type: str
    topic: str = ""
    route: str = "retrieval"
    max_results: int | None = None
    source_types: list[SourceType] | None = None
    filters: RetrievalFilters | None = None
    question_id: str | None = None


class RetrievalSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    insurance_type: str
    max_results: int | None = None
    search_mode: SearchMode = SearchMode.HYBRID
    source_types: list[SourceType] | None = None
    filters: RetrievalFilters | None = None


class RetrievalRunResponse(BaseModel):
    result: RetrievalAgentOutput
    run_id: str
    duration_ms: int
    index_version: str | None
    search_mode: SearchMode
    timestamp: str
    mock_mode: bool


class RetrievalConfigResponse(BaseModel):
    agent_id: str = "retrieval"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    default_search_mode: SearchMode
    max_results_default: int
    mock_mode: bool
    query_expansion_enabled: bool
    chunk_size: int
    score_threshold: float
    evidence_min_sources: int
    evidence_min_score: float
