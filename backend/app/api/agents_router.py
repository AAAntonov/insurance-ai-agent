from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.router.exceptions import (
    RouterAgentDisabledError,
    RouterAgentError,
    RouterEmptyQuestionError,
    RouterInvalidStructuredResponseError,
    RouterMissingApiKeyError,
    RouterMissingPromptError,
    RouterProviderUnavailableError,
    RouterTimeoutError,
    RouterUnknownInsuranceTypeError,
    RouterUnknownMethodologistGroupError,
    RouterUnknownModelError,
)
from app.agents.router.schemas import RouterConfigResponse, RouterRunRequest, RouterRunResponse
from app.agents.router.service import RouterAgentService, get_router_service
from app.auth.dependencies import get_current_user, require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/agents/router")

RouterAccess = Annotated[User, Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST))]


def _map_router_error(exc: RouterAgentError) -> HTTPException:
    status_map = {
        RouterEmptyQuestionError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        RouterInvalidStructuredResponseError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        RouterUnknownInsuranceTypeError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        RouterUnknownMethodologistGroupError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        RouterAgentDisabledError: status.HTTP_403_FORBIDDEN,
        RouterMissingPromptError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        RouterUnknownModelError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        RouterMissingApiKeyError: status.HTTP_503_SERVICE_UNAVAILABLE,
        RouterProviderUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
        RouterTimeoutError: status.HTTP_504_GATEWAY_TIMEOUT,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/run", response_model=RouterRunResponse)
async def run_router_agent(
    request: RouterRunRequest,
    current_user: RouterAccess,
    service: RouterAgentService = Depends(get_router_service),
) -> RouterRunResponse:
    try:
        return await service.run_with_error_logging(current_user.id, request)
    except RouterAgentError as exc:
        raise _map_router_error(exc) from exc


@router.get("/config", response_model=RouterConfigResponse)
def get_router_config(
    _: RouterAccess,
    service: RouterAgentService = Depends(get_router_service),
) -> RouterConfigResponse:
    try:
        return service.get_config_summary()
    except RouterAgentError as exc:
        raise _map_router_error(exc) from exc
