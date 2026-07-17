from enum import StrEnum


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    CLARIFICATION_REQUIRED = "clarification_required"
    FAILED = "failed"


class ClaimSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
