"""Исключения Citation Agent."""


class CitationAgentError(Exception):
    error_type: str = "citation_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class CitationAgentDisabledError(CitationAgentError):
    error_type = "agent_disabled"


class CitationMissingAnswerError(CitationAgentError):
    error_type = "missing_answer_result"


class CitationMissingRetrievalError(CitationAgentError):
    error_type = "missing_retrieval_result"


class CitationEmptyCitationsError(CitationAgentError):
    error_type = "empty_citations"


class CitationUnknownInsuranceTypeError(CitationAgentError):
    error_type = "unknown_insurance_type"


class CitationMissingPromptError(CitationAgentError):
    error_type = "missing_prompt"


class CitationUnknownModelError(CitationAgentError):
    error_type = "unknown_model"
