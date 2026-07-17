from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.quality.exceptions import (
    QualityAgentDisabledError,
    QualityAgentError,
    QualityMissingInputError,
    QualityMissingPromptError,
    QualityUnknownModelError,
)
from app.agents.quality.schemas import QualityConfigResponse, QualityRunRequest, QualityRunResponse
from app.agents.quality.service import QualityAgentService, get_quality_service
from app.auth.dependencies import require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/agents/quality")

QualityAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _map_quality_error(exc: QualityAgentError) -> HTTPException:
    status_map = {
        QualityMissingInputError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        QualityAgentDisabledError: status.HTTP_403_FORBIDDEN,
        QualityMissingPromptError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        QualityUnknownModelError: status.HTTP_500_INTERNAL_SERVER_ERROR,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/run", response_model=QualityRunResponse)
def run_quality_agent(
    request: QualityRunRequest,
    current_user: QualityAccess,
    service: QualityAgentService = Depends(get_quality_service),
) -> QualityRunResponse:
    try:
        return service.run_with_error_logging(current_user.id, request)
    except QualityAgentError as exc:
        raise _map_quality_error(exc) from exc


@router.get("/config", response_model=QualityConfigResponse)
def get_quality_config(
    _: QualityAccess,
    service: QualityAgentService = Depends(get_quality_service),
) -> QualityConfigResponse:
    try:
        return service.get_config_summary()
    except QualityAgentError as exc:
        raise _map_quality_error(exc) from exc
