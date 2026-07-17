from app.auth.models import UserRole
from app.tasks.enums import TaskStatus

ALLOWED_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.NEW: {TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.ASSIGNED: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {
        TaskStatus.WAITING_FOR_CLARIFICATION,
        TaskStatus.ANSWERED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.WAITING_FOR_CLARIFICATION: {TaskStatus.IN_PROGRESS},
    TaskStatus.ANSWERED: {TaskStatus.CLOSED},
    TaskStatus.CLOSED: set(),
    TaskStatus.CANCELLED: set(),
}

ADMIN_ONLY_TARGETS = {TaskStatus.CANCELLED}


def can_transition(
    current: TaskStatus,
    target: TaskStatus,
    *,
    user_role: UserRole,
) -> bool:
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        return False
    if target in ADMIN_ONLY_TARGETS and user_role != UserRole.ADMIN:
        return False
    return True
