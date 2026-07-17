from typing import Any

from pydantic import BaseModel, Field

from app.knowledge.enums import KnowledgeStatus, KnowledgeType


class Knowledge(BaseModel):
    id: str
    title: str
    text: str
    short_summary: str = ""
    insurance_types: list[str] = Field(default_factory=list)
    topic: str = ""
    knowledge_type: KnowledgeType = KnowledgeType.EXPERT_EXPLANATION
    source_task_id: str | None = None
    source_question_id: str | None = None
    source_document_id: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    article: str | None = None
    paragraph: str | None = None
    page: str | None = None
    version: str = "1.0"
    status: KnowledgeStatus = KnowledgeStatus.DRAFT
    effective_from: str | None = None
    effective_to: str | None = None
    author_id: str | None = None
    approved_by: str | None = None
    created_at: str
    updated_at: str
    approved_at: str | None = None
    archived_at: str | None = None
    supersedes_id: str | None = None
    superseded_by_id: str | None = None
    tags: list[str] = Field(default_factory=list)
    confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def is_effective_on(self, as_of: str | None = None) -> bool:
        if self.status != KnowledgeStatus.ACTIVE:
            return False
        if as_of:
            if self.effective_from and as_of < self.effective_from:
                return False
            if self.effective_to and as_of > self.effective_to:
                return False
        return True
