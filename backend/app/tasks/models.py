from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.tasks.enums import TaskPriority, TaskStatus


class TaskComment(BaseModel):
    id: str
    user_id: str
    user_role: str
    text: str
    created_at: str


class AuditLogEntry(BaseModel):
    id: str
    timestamp: str
    user_id: str
    user_role: str
    action: str
    previous_state: dict[str, Any] = Field(default_factory=dict)
    new_state: dict[str, Any] = Field(default_factory=dict)
    comment: str | None = None


class MethodologistSource(BaseModel):
    source_id: str | None = None
    source_type: str = "document"
    title: str
    document_id: str | None = None
    page: str | None = None
    article: str | None = None
    paragraph: str | None = None
    version: str | None = None
    manual: bool = False


class MethodologistAnswer(BaseModel):
    answer: str = ""
    short_answer: str = ""
    sources: list[MethodologistSource] = Field(default_factory=list)
    expert_comment: str | None = None
    is_expert_opinion: bool = False
    requires_knowledge_update: bool = False
    knowledge_candidate_title: str | None = None
    knowledge_candidate_summary: str | None = None
    used_source_ids: list[str] = Field(default_factory=list)
    draft: bool = False
    submitted_at: str | None = None


class Task(BaseModel):
    id: str
    question_id: str
    created_at: str
    updated_at: str
    created_by: str
    insurance_type: str
    topic: str
    methodologist_group: str
    assigned_to: str | None = None
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.NEW
    escalation_reason: str = ""
    quality_decision: str = ""
    quality_status: str = ""
    question: str = ""
    router_summary: str = ""
    retrieval_summary: str = ""
    answer_summary: str = ""
    citation_summary: str = ""
    ai_answer: str = ""
    source_ids: list[str] = Field(default_factory=list)
    employee_id: str = ""
    methodologist_answer: MethodologistAnswer | None = None
    methodologist_sources: list[MethodologistSource] = Field(default_factory=list)
    started_at: str | None = None
    answered_at: str | None = None
    closed_at: str | None = None
    due_at: str | None = None
    clarification_question: str | None = None
    clarification_requested_at: str | None = None
    clarification_requested_by: str | None = None
    clarification_response: str | None = None
    clarification_responded_at: str | None = None
    comments: list[TaskComment] = Field(default_factory=list)
    audit_log: list[AuditLogEntry] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def is_open(self) -> bool:
        return self.status not in (TaskStatus.CLOSED, TaskStatus.CANCELLED)
