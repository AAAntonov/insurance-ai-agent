from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import require_any_role, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.storage.exceptions import ConcurrentWriteError, CorruptedJsonError
from app.tasks.exceptions import (
    EmptyAnswerError,
    InvalidStatusTransitionError,
    TaskAccessDeniedError,
    TaskAlreadyClaimedError,
    TaskError,
    TaskNotFoundError,
    TaskWrongGroupError,
    UnknownGroupError,
    UnknownInsuranceTypeError,
    UserNotFoundError,
)
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.schemas import (
    AssignTaskRequest,
    ClarificationRequest,
    ClarificationResponseRequest,
    CloseTaskRequest,
    DraftAnswerRequest,
    FromQualityRequest,
    FromQualityResponse,
    PriorityChangeRequest,
    StatusChangeRequest,
    SubmitAnswerRequest,
    TaskHistoryResponse,
    TaskListFilters,
    TaskListResponse,
    TaskWithSla,
)
from app.tasks.service import TaskService, get_task_service

router = APIRouter(prefix="/tasks")

MethodologistAccess = Annotated[User, Depends(require_any_role(UserRole.METHODOLOGIST, UserRole.ADMIN))]
TaskWriteAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]
AdminAccess = Annotated[User, Depends(require_role(UserRole.ADMIN))]


def _map_task_error(exc: TaskError) -> HTTPException:
    status_map = {
        TaskNotFoundError: status.HTTP_404_NOT_FOUND,
        TaskAccessDeniedError: status.HTTP_403_FORBIDDEN,
        TaskAlreadyClaimedError: status.HTTP_409_CONFLICT,
        TaskWrongGroupError: status.HTTP_403_FORBIDDEN,
        InvalidStatusTransitionError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        EmptyAnswerError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        UnknownGroupError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        UnknownInsuranceTypeError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        UserNotFoundError: status.HTTP_404_NOT_FOUND,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/from-quality", response_model=FromQualityResponse)
def create_task_from_quality(
    request: FromQualityRequest,
    current_user: AdminAccess,
    service: TaskService = Depends(get_task_service),
) -> FromQualityResponse:
    try:
        return service.create_from_quality(current_user, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except (ConcurrentWriteError, CorruptedJsonError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("", response_model=TaskListResponse)
def list_tasks(
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
    status_filter: TaskStatus | None = Query(None, alias="status"),
    insurance_type: str | None = None,
    methodologist_group: str | None = None,
    assigned_to: str | None = None,
    priority: TaskPriority | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
) -> TaskListResponse:
    try:
        filters = TaskListFilters(
            status=status_filter,
            insurance_type=insurance_type,
            methodologist_group=methodologist_group,
            assigned_to=assigned_to,
            priority=priority,
            date_from=date_from,
            date_to=date_to,
            search=search,
        )
        return service.list_tasks(current_user, filters)
    except TaskError as exc:
        raise _map_task_error(exc) from exc


@router.get("/{task_id}", response_model=TaskWithSla)
def get_task(
    task_id: str,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.get_task(current_user, task_id)
    except TaskError as exc:
        raise _map_task_error(exc) from exc


@router.post("/{task_id}/claim", response_model=TaskWithSla)
def claim_task(
    task_id: str,
    current_user: Annotated[User, Depends(require_role(UserRole.METHODOLOGIST))],
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.claim_task(current_user, task_id)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/release", response_model=TaskWithSla)
def release_task(
    task_id: str,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.release_task(current_user, task_id)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/assign", response_model=TaskWithSla)
def assign_task(
    task_id: str,
    request: AssignTaskRequest,
    current_user: AdminAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.assign_task(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/status", response_model=TaskWithSla)
def change_status(
    task_id: str,
    request: StatusChangeRequest,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.change_status(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{task_id}/draft", response_model=TaskWithSla)
def save_draft(
    task_id: str,
    request: DraftAnswerRequest,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.save_draft(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/answer", response_model=TaskWithSla)
def submit_answer(
    task_id: str,
    request: SubmitAnswerRequest,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.submit_answer(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/request-clarification", response_model=TaskWithSla)
def request_clarification(
    task_id: str,
    request: ClarificationRequest,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.request_clarification(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/clarification-response", response_model=TaskWithSla)
def clarification_response(
    task_id: str,
    request: ClarificationResponseRequest,
    current_user: Annotated[User, Depends(require_role(UserRole.EMPLOYEE))],
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.submit_clarification_response(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/close", response_model=TaskWithSla)
def close_task(
    task_id: str,
    request: CloseTaskRequest,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.close_task(current_user, task_id, request)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{task_id}/priority", response_model=TaskWithSla)
def change_priority(
    task_id: str,
    request: PriorityChangeRequest,
    current_user: AdminAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskWithSla:
    try:
        return service.change_priority(current_user, task_id, request.priority)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{task_id}/history", response_model=TaskHistoryResponse)
def task_history(
    task_id: str,
    current_user: MethodologistAccess,
    service: TaskService = Depends(get_task_service),
) -> TaskHistoryResponse:
    try:
        task = service.get_history(current_user, task_id)
        return TaskHistoryResponse(audit_log=task.audit_log, comments=task.comments)
    except TaskError as exc:
        raise _map_task_error(exc) from exc
