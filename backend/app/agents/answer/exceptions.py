"""Исключения Answer Agent."""


class AnswerAgentError(Exception):
    error_type: str = "answer_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class AnswerAgentDisabledError(AnswerAgentError):
    error_type = "agent_disabled"


class AnswerEmptyQuestionError(AnswerAgentError):
    error_type = "empty_question"


class AnswerMissingRetrievalError(AnswerAgentError):
    error_type = "missing_retrieval_result"


class AnswerNoSourcesError(AnswerAgentError):
    error_type = "no_sources"


class AnswerUnknownInsuranceTypeError(AnswerAgentError):
    error_type = "unknown_insurance_type"


class AnswerInvalidRouteError(AnswerAgentError):
    error_type = "invalid_route"


class AnswerUnknownSourceIdError(AnswerAgentError):
    error_type = "unknown_source_id"


class AnswerInvalidCitationError(AnswerAgentError):
    error_type = "invalid_citation"


class AnswerMissingPromptError(AnswerAgentError):
    error_type = "missing_prompt"


class AnswerUnknownModelError(AnswerAgentError):
    error_type = "unknown_model"


class AnswerMissingApiKeyError(AnswerAgentError):
    error_type = "missing_api_key"


class AnswerProviderUnavailableError(AnswerAgentError):
    error_type = "provider_unavailable"


class AnswerTimeoutError(AnswerAgentError):
    error_type = "timeout"


class AnswerInvalidStructuredResponseError(AnswerAgentError):
    error_type = "invalid_structured_response"


class AnswerContextLimitError(AnswerAgentError):
    error_type = "context_limit_exceeded"
