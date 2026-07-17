from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.agents.answer.schemas import AnswerAgentOutput
from app.agents.citation.schemas import CitationAgentOutput
from app.agents.quality.schemas import QualityAgentOutput
from app.agents.router.schemas import RouterAgentOutput
from app.retrieval.models import RetrievalAgentOutput
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.models import AuditLogEntry, MethodologistAnswer, MethodologistSource, Task, TaskComment


class TaskListFilters(BaseModel):
    status: TaskStatus | None = None
    insurance_type: str | None = None
    methodologist_group: str | None = None
    assigned_to: str | None = None
    priority: TaskPriority | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    search: str | None = None


class TaskSummaryCounts(BaseModel):
    new: int = 0
    assigned: int = 0
    in_progress: int = 0
    waiting_for_clarification: int = 0
    answered: int = 0
    closed: int = 0
    cancelled: int = 0
    overdue: int = 0


class TaskListResponse(BaseModel):
    tasks: list[Task]
    total: int
    counts: TaskSummaryCounts


class AssignTaskRequest(BaseModel):
    methodologist_id: str


class StatusChangeRequest(BaseModel):
    status: TaskStatus
    comment: str | None = None


class DraftAnswerRequest(BaseModel):
    answer: str = ""
    short_answer: str = ""
    sources: list[MethodologistSource] = Field(default_factory=list)
    expert_comment: str | None = None
    is_expert_opinion: bool = False
    requires_knowledge_update: bool = False
    knowledge_candidate_title: str | None = None
    knowledge_candidate_summary: str | None = None
    used_source_ids: list[str] = Field(default_factory=list)


class SubmitAnswerRequest(DraftAnswerRequest):
    answer: str = Field(min_length=1)
    short_answer: str = Field(min_length=1)


class ClarificationRequest(BaseModel):
    clarification_question: str = Field(min_length=1)
    comment: str | None = None


class ClarificationResponseRequest(BaseModel):
    clarification_response: str = Field(min_length=1)


class CloseTaskRequest(BaseModel):
    comment: str | None = None


class PriorityChangeRequest(BaseModel):
    priority: TaskPriority


class FromQualityRequest(BaseModel):
    question_id: str
    employee_id: str
    question: str
    router_result: RouterAgentOutput
    retrieval_result: RetrievalAgentOutput
    answer_result: AnswerAgentOutput
    citation_result: CitationAgentOutput
    quality_result: QualityAgentOutput
    priority: TaskPriority | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class FromQualityResponse(BaseModel):
    task: Task | None = None
    created: bool = False
    updated: bool = False
    skipped: bool = False
    reason: str | None = None


class TaskHistoryResponse(BaseModel):
    audit_log: list[AuditLogEntry]
    comments: list[TaskComment]


class SlaStatus(BaseModel):
    due_at: str | None
    status: str  # on_time | due_soon | overdue
    hours_remaining: float | None = None


class TaskWithSla(Task):
    sla_status: SlaStatus | None = None
