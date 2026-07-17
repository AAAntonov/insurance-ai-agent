"""Исключения Quality Agent."""


class QualityAgentError(Exception):
    error_type: str = "quality_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class QualityAgentDisabledError(QualityAgentError):
    error_type = "agent_disabled"


class QualityMissingInputError(QualityAgentError):
    error_type = "missing_input"


class QualityMissingPromptError(QualityAgentError):
    error_type = "missing_prompt"


class QualityUnknownModelError(QualityAgentError):
    error_type = "unknown_model"
