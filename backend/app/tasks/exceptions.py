class TaskError(Exception):
    error_type: str = "task_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class TaskNotFoundError(TaskError):
    error_type = "task_not_found"


class TaskAccessDeniedError(TaskError):
    error_type = "access_denied"


class TaskAlreadyClaimedError(TaskError):
    error_type = "task_already_claimed"


class TaskWrongGroupError(TaskError):
    error_type = "wrong_group"


class InvalidStatusTransitionError(TaskError):
    error_type = "invalid_status_transition"


class EmptyAnswerError(TaskError):
    error_type = "empty_answer"


class UnknownGroupError(TaskError):
    error_type = "unknown_group"


class UnknownInsuranceTypeError(TaskError):
    error_type = "unknown_insurance_type"


class DuplicateTaskError(TaskError):
    error_type = "duplicate_task"


class UserNotFoundError(TaskError):
    error_type = "user_not_found"
