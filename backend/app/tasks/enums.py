from enum import StrEnum


class TaskStatus(StrEnum):
    NEW = "new"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_CLARIFICATION = "waiting_for_clarification"
    ANSWERED = "answered"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


OPEN_TASK_STATUSES = {
    TaskStatus.NEW,
    TaskStatus.ASSIGNED,
    TaskStatus.IN_PROGRESS,
    TaskStatus.WAITING_FOR_CLARIFICATION,
    TaskStatus.ANSWERED,
}
