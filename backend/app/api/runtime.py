from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import require_any_role, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.runtime.exceptions import (
    InvalidResumeError,
    InvalidRunStatusError,
    MaxNodeExecutionsError,
    RetryNotPermittedError,
    RunAccessDeniedError,
    RunNotFoundError,
    TaskNotAnsweredError,
    UnknownHandlerError,
)
from app.runtime.schemas import (
    CreateRunRequest,
    ResumeRunRequest,
    RetryRunRequest,
    RunDebugResponse,
    RunListFilters,
    RunPublicResponse,
)
from app.runtime.service import RuntimeService, get_runtime_service

router = APIRouter(prefix="/runtime")

RuntimeUser = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


def _http_error(exc: Exception) -> HTTPException:
    mapping = {
        RunNotFoundError: (status.HTTP_404_NOT_FOUND, str(exc)),
        RunAccessDeniedError: (status.HTTP_403_FORBIDDEN, "Нет доступа к запуску"),
        InvalidResumeError: (status.HTTP_400_BAD_REQUEST, str(exc)),
        InvalidRunStatusError: (status.HTTP_409_CONFLICT, str(exc)),
        TaskNotAnsweredError: (status.HTTP_409_CONFLICT, str(exc)),
        MaxNodeExecutionsError: (status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)),
        RetryNotPermittedError: (status.HTTP_403_FORBIDDEN, str(exc)),
        UnknownHandlerError: (status.HTTP_500_INTERNAL_SERVER_ERROR, str(exc)),
    }
    for etype, (code, detail) in mapping.items():
        if isinstance(exc, etype):
            return HTTPException(status_code=code, detail=detail)
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/runs", response_model=RunPublicResponse, status_code=status.HTTP_201_CREATED)
async def create_run(
    request: CreateRunRequest,
    current_user: RuntimeUser,
    service: RuntimeService = Depends(get_runtime_service),
) -> RunPublicResponse:
    try:
        return await service.create_run(current_user, request)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.get("/runs", response_model=list[RunPublicResponse])
def list_runs(
    current_user: RuntimeUser,
    status_filter: str | None = None,
    user_id: str | None = None,
    insurance_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    service: RuntimeService = Depends(get_runtime_service),
) -> list[RunPublicResponse]:
    filters = RunListFilters(
        status=status_filter,
        user_id=user_id,
        insurance_type=insurance_type,
        date_from=date_from,
        date_to=date_to,
    )
    try:
        return service.list_runs(current_user, filters)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.get("/runs/{run_id}")
def get_run(
    run_id: str,
    current_user: RuntimeUser,
    debug: bool = False,
    service: RuntimeService = Depends(get_runtime_service),
):
    try:
        result = service.get_run(current_user, run_id, debug=debug and current_user.role == UserRole.ADMIN)
        return result.model_dump(mode="json")
    except Exception as exc:
        raise _http_error(exc) from exc


@router.get("/runs/{run_id}/events")
def get_run_events(
    run_id: str,
    current_user: RuntimeUser,
    service: RuntimeService = Depends(get_runtime_service),
):
    try:
        return service.get_events(current_user, run_id)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/runs/{run_id}/resume", response_model=RunPublicResponse)
async def resume_run(
    run_id: str,
    request: ResumeRunRequest,
    current_user: RuntimeUser,
    service: RuntimeService = Depends(get_runtime_service),
) -> RunPublicResponse:
    try:
        return await service.resume_run(current_user, run_id, request)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/runs/{run_id}/cancel", response_model=RunPublicResponse)
async def cancel_run(
    run_id: str,
    current_user: RuntimeUser,
    service: RuntimeService = Depends(get_runtime_service),
) -> RunPublicResponse:
    try:
        return await service.cancel_run(current_user, run_id)
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/runs/{run_id}/retry", response_model=RunPublicResponse)
async def retry_run(
    run_id: str,
    request: RetryRunRequest,
    current_user: AdminUser,
    service: RuntimeService = Depends(get_runtime_service),
) -> RunPublicResponse:
    try:
        return await service.retry_run(current_user, run_id, request)
    except Exception as exc:
        raise _http_error(exc) from exc
