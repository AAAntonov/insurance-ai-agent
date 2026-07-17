class KnowledgeAgentError(Exception):
    error_type: str = "knowledge_agent_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class KnowledgeAgentDisabledError(KnowledgeAgentError):
    error_type = "agent_disabled"


class KnowledgeMissingPromptError(KnowledgeAgentError):
    error_type = "missing_prompt"


class KnowledgeUnknownModelError(KnowledgeAgentError):
    error_type = "unknown_model"


class KnowledgeEmptyAnswerError(KnowledgeAgentError):
    error_type = "empty_answer"
