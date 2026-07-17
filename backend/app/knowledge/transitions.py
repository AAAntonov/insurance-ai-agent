from app.auth.models import UserRole
from app.knowledge.enums import KnowledgeStatus

ALLOWED_TRANSITIONS: dict[KnowledgeStatus, set[KnowledgeStatus]] = {
    KnowledgeStatus.DRAFT: {KnowledgeStatus.PENDING_REVIEW, KnowledgeStatus.ACTIVE, KnowledgeStatus.REJECTED},
    KnowledgeStatus.PENDING_REVIEW: {KnowledgeStatus.ACTIVE, KnowledgeStatus.REJECTED, KnowledgeStatus.DRAFT},
    KnowledgeStatus.ACTIVE: {KnowledgeStatus.ARCHIVED},
    KnowledgeStatus.ARCHIVED: set(),
    KnowledgeStatus.REJECTED: set(),
}


def can_transition(current: KnowledgeStatus, target: KnowledgeStatus) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())
