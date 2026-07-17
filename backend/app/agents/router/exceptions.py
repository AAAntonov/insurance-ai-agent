"""Исключения Router Agent."""


class RouterAgentError(Exception):
    """Базовая ошибка Router Agent."""

    error_type: str = "router_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class RouterAgentDisabledError(RouterAgentError):
    error_type = "agent_disabled"


class RouterEmptyQuestionError(RouterAgentError):
    error_type = "empty_question"


class RouterMissingPromptError(RouterAgentError):
    error_type = "missing_prompt"


class RouterUnknownModelError(RouterAgentError):
    error_type = "unknown_model"


class RouterUnknownModelError(RouterAgentError):
    error_type = "unknown_model"


class RouterMissingApiKeyError(RouterAgentError):
    error_type = "missing_api_key"


class RouterProviderUnavailableError(RouterAgentError):
    error_type = "provider_unavailable"


class RouterTimeoutError(RouterAgentError):
    error_type = "timeout"


class RouterInvalidStructuredResponseError(RouterAgentError):
    error_type = "invalid_structured_response"


class RouterUnknownInsuranceTypeError(RouterAgentError):
    error_type = "unknown_insurance_type"


class RouterUnknownMethodologistGroupError(RouterAgentError):
    error_type = "unknown_methodologist_group"
