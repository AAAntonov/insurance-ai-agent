from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.dashboard.enums import FeedbackRating, FeedbackReason, TimeseriesInterval


class DashboardFilter(BaseModel):
    date_from: str | None = None
    date_to: str | None = None
    insurance_type: str | None = None
    topic: str | None = None
    methodologist_group: str | None = None
    methodologist_id: str | None = None
    run_status: str | None = None
    task_status: str | None = None
    answer_type: str | None = None
    graph_version: str | None = None


class DataQualityWarning(BaseModel):
    source: str
    skipped_count: int = 0
    message: str = ""


class DashboardSummary(BaseModel):
    total_requests: int = 0
    unique_employees: int = 0
    completed_runs: int = 0
    successful_automatic_answers: int = 0
    escalated_to_methodologist: int = 0
    unsupported: int = 0
    clarification: int = 0
    failed: int = 0
    positive_ratings: int = 0
    negative_ratings: int = 0
    positive_rating_ratio: float | None = None
    automatic_answer_ratio: float | None = None
    avg_full_response_time_ms: float | None = None
    median_full_response_time_ms: float | None = None
    avg_methodologist_response_time_ms: float | None = None
    open_tasks: int = 0
    overdue_tasks: int = 0
    active_knowledge_count: int = 0
    active_documents_count: int = 0
    new_knowledge_in_period: int = 0


class TimeSeriesPoint(BaseModel):
    period: str
    value: float
    label: str | None = None


class AgentMetric(BaseModel):
    agent_id: str
    total_runs: int = 0
    successful: int = 0
    failed: int = 0
    avg_duration_ms: float | None = None
    p50_duration_ms: float | None = None
    p95_duration_ms: float | None = None
    mock_runs: int = 0
    real_runs: int = 0
    retries: int = 0
    error_types: dict[str, int] = Field(default_factory=dict)
    participation_in_runs: int = 0


class RouterMetrics(BaseModel):
    by_insurance_type: dict[str, int] = Field(default_factory=dict)
    by_route: dict[str, int] = Field(default_factory=dict)
    confidence_distribution: dict[str, int] = Field(default_factory=dict)
    clarification_rate: float | None = None
    unsupported_rate: float | None = None
    methodologist_route_rate: float | None = None


class RetrievalMetrics(BaseModel):
    sufficient_evidence_rate: float | None = None
    avg_returned_count: float | None = None
    avg_score: float | None = None
    by_search_mode: dict[str, int] = Field(default_factory=dict)
    empty_results_rate: float | None = None
    top_documents: list[dict[str, Any]] = Field(default_factory=list)
    top_knowledge: list[dict[str, Any]] = Field(default_factory=list)
    questions_without_sources: int = 0


class AnswerMetrics(BaseModel):
    answered: int = 0
    insufficient_evidence: int = 0
    clarification_required: int = 0
    needs_methodologist: int = 0
    unsupported_claims_count: int = 0


class CitationMetrics(BaseModel):
    valid: int = 0
    partially_valid: int = 0
    invalid: int = 0
    hallucinated_sources: int = 0
    invalid_metadata_count: int = 0


class QualityMetrics(BaseModel):
    deliver_answer: int = 0
    retry_retrieval: int = 0
    retry_answer: int = 0
    escalate_methodologist: int = 0
    ask_clarification: int = 0
    unsupported: int = 0
    fail: int = 0


class MethodologistMetrics(BaseModel):
    methodologist_id: str | None = None
    received_tasks: int = 0
    claimed_tasks: int = 0
    answered_tasks: int = 0
    closed_tasks: int = 0
    overdue_tasks: int = 0
    avg_time_to_claim_ms: float | None = None
    avg_response_time_ms: float | None = None
    sla_compliance_rate: float | None = None
    knowledge_created: int = 0
    knowledge_approved: int = 0


class KnowledgeMetrics(BaseModel):
    draft: int = 0
    pending_review: int = 0
    active: int = 0
    archived: int = 0
    rejected: int = 0
    by_insurance_type: dict[str, int] = Field(default_factory=dict)
    by_knowledge_type: dict[str, int] = Field(default_factory=dict)
    new_versions: int = 0
    duplicate_candidates_found: int = 0
    create_decisions: int = 0
    update_decisions: int = 0
    merge_decisions: int = 0
    top_used: list[dict[str, Any]] = Field(default_factory=list)
    unused_count: int = 0
    expired_count: int = 0


class DocumentMetrics(BaseModel):
    active: int = 0
    archived: int = 0
    index_errors: int = 0
    total_chunks: int = 0
    last_indexed_at: str | None = None
    top_used: list[dict[str, Any]] = Field(default_factory=list)
    unused_count: int = 0
    expired_count: int = 0
    missing_version_or_period: int = 0
    missing_text_count: int = 0


class FeedbackAnalytics(BaseModel):
    positive: int = 0
    negative: int = 0
    by_reason: dict[str, int] = Field(default_factory=dict)
    by_insurance_type: dict[str, int] = Field(default_factory=dict)
    negative_details: list[dict[str, Any]] = Field(default_factory=list)


class ProblemTopic(BaseModel):
    topic: str
    insurance_type: str | None = None
    escalations: int = 0
    negative_feedback: int = 0
    insufficient_evidence: int = 0
    invalid_citation: int = 0
    retries: int = 0
    unanswered: int = 0
    score: int = 0


class DashboardMeta(BaseModel):
    generated_at: str
    cache_hit: bool = False
    schema_version: str = "1.0"
    warnings: list[DataQualityWarning] = Field(default_factory=list)
    role_scope: str = "admin"
    filters_applied: DashboardFilter = Field(default_factory=DashboardFilter)


class DashboardBundle(BaseModel):
    meta: DashboardMeta
    summary: DashboardSummary
    agents: list[AgentMetric]
    router: RouterMetrics
    retrieval: RetrievalMetrics
    answer: AnswerMetrics
    citation: CitationMetrics
    quality: QualityMetrics
    methodologists: list[MethodologistMetrics]
    knowledge: KnowledgeMetrics
    documents: DocumentMetrics
    feedback: FeedbackAnalytics
    problem_topics: list[ProblemTopic]
    timeseries: dict[str, list[TimeSeriesPoint]] = Field(default_factory=dict)


class CacheStatus(BaseModel):
    exists: bool
    generated_at: str | None = None
    schema_version: str | None = None
    filter_key: str | None = None
    source_mtimes: dict[str, float] = Field(default_factory=dict)


class CacheRebuildResponse(BaseModel):
    message: str
    duration_ms: int
    record_counts: dict[str, int]
    warnings: list[DataQualityWarning] = Field(default_factory=list)


class FeedbackCreateRequest(BaseModel):
    question_id: str | None = None
    run_id: str | None = None
    rating: FeedbackRating
    reason: FeedbackReason | None = None
    comment: str | None = None


class FeedbackRecord(BaseModel):
    id: str
    question_id: str | None = None
    run_id: str | None = None
    user_id: str
    rating: FeedbackRating
    reason: FeedbackReason | None = None
    comment: str | None = None
    created_at: str
    updated_at: str | None = None
