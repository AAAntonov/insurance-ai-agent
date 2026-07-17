from enum import StrEnum


class KnowledgeType(StrEnum):
    EXPERT_EXPLANATION = "expert_explanation"
    FAQ = "faq"
    RULE = "rule"
    EXCEPTION = "exception"
    TEMPORARY_RULE = "temporary_rule"
    PROCESS_INSTRUCTION = "process_instruction"


class KnowledgeStatus(StrEnum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    ACTIVE = "active"
    ARCHIVED = "archived"
    REJECTED = "rejected"


class RecommendedAction(StrEnum):
    CREATE_NEW = "create_new"
    UPDATE_EXISTING = "update_existing"
    MERGE_WITH_EXISTING = "merge_with_existing"
    REJECT = "reject"
    NEEDS_REVIEW = "needs_review"
