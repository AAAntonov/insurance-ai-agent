from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.citation.exceptions import (
    CitationAgentDisabledError,
    CitationAgentError,
    CitationMissingAnswerError,
    CitationMissingPromptError,
    CitationMissingRetrievalError,
    CitationUnknownInsuranceTypeError,
    CitationUnknownModelError,
)
from app.agents.citation.schemas import CitationConfigResponse, CitationRunRequest, CitationRunResponse
from app.agents.citation.service import CitationAgentService, get_citation_service
from app.auth.dependencies import require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/agents/citation")

CitationAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _map_citation_error(exc: CitationAgentError) -> HTTPException:
    status_map = {
        CitationMissingAnswerError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        CitationMissingRetrievalError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        CitationUnknownInsuranceTypeError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        CitationAgentDisabledError: status.HTTP_403_FORBIDDEN,
        CitationMissingPromptError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        CitationUnknownModelError: status.HTTP_500_INTERNAL_SERVER_ERROR,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/run", response_model=CitationRunResponse)
def run_citation_agent(
    request: CitationRunRequest,
    current_user: CitationAccess,
    service: CitationAgentService = Depends(get_citation_service),
) -> CitationRunResponse:
    try:
        return service.run_with_error_logging(current_user.id, request)
    except CitationAgentError as exc:
        raise _map_citation_error(exc) from exc


@router.get("/config", response_model=CitationConfigResponse)
def get_citation_config(
    _: CitationAccess,
    service: CitationAgentService = Depends(get_citation_service),
) -> CitationConfigResponse:
    try:
        return service.get_config_summary()
    except CitationAgentError as exc:
        raise _map_citation_error(exc) from exc
