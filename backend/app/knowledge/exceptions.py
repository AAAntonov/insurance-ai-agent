class KnowledgeError(Exception):
    error_type: str = "knowledge_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class KnowledgeNotFoundError(KnowledgeError):
    error_type = "knowledge_not_found"


class KnowledgeAccessDeniedError(KnowledgeError):
    error_type = "access_denied"


class KnowledgeInvalidStatusError(KnowledgeError):
    error_type = "invalid_status"


class KnowledgeInvalidTransitionError(KnowledgeError):
    error_type = "invalid_transition"


class KnowledgeDuplicateIdError(KnowledgeError):
    error_type = "duplicate_id"


class KnowledgeVersionError(KnowledgeError):
    error_type = "version_error"


class KnowledgeIndexingError(KnowledgeError):
    error_type = "indexing_error"


class TaskNotReadyForKnowledgeError(KnowledgeError):
    error_type = "task_not_ready"


class EmptyMethodologistAnswerError(KnowledgeError):
    error_type = "empty_answer"
