from enum import StrEnum


class QualityDecision(StrEnum):
    DELIVER_ANSWER = "deliver_answer"
    ASK_CLARIFICATION = "ask_clarification"
    RETRY_RETRIEVAL = "retry_retrieval"
    RETRY_ANSWER = "retry_answer"
    ESCALATE_METHODOLOGIST = "escalate_methodologist"
    UNSUPPORTED = "unsupported"
    FAIL = "fail"


class QualityStatus(StrEnum):
    PASSED = "passed"
    PASSED_WITH_WARNINGS = "passed_with_warnings"
    FAILED = "failed"
    INSUFFICIENT_DATA = "insufficient_data"


class CheckStatus(StrEnum):
    PASS = "pass"
    WARNING = "warning"
    FAIL = "fail"
