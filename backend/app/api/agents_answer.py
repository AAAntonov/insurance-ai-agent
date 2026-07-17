from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.answer.exceptions import (
    AnswerAgentDisabledError,
    AnswerAgentError,
    AnswerContextLimitError,
    AnswerEmptyQuestionError,
    AnswerInvalidCitationError,
    AnswerInvalidRouteError,
    AnswerInvalidStructuredResponseError,
    AnswerMissingApiKeyError,
    AnswerMissingPromptError,
    AnswerMissingRetrievalError,
    AnswerProviderUnavailableError,
    AnswerTimeoutError,
    AnswerUnknownInsuranceTypeError,
    AnswerUnknownModelError,
    AnswerUnknownSourceIdError,
)
from app.agents.answer.schemas import AnswerConfigResponse, AnswerRunRequest, AnswerRunResponse
from app.agents.answer.service import AnswerAgentService, get_answer_service
from app.auth.dependencies import require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/agents/answer")

AnswerAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _map_answer_error(exc: AnswerAgentError) -> HTTPException:
    status_map = {
        AnswerEmptyQuestionError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerMissingRetrievalError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerInvalidRouteError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerUnknownInsuranceTypeError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerUnknownSourceIdError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerInvalidCitationError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerInvalidStructuredResponseError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerContextLimitError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        AnswerAgentDisabledError: status.HTTP_403_FORBIDDEN,
        AnswerMissingPromptError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        AnswerUnknownModelError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        AnswerMissingApiKeyError: status.HTTP_503_SERVICE_UNAVAILABLE,
        AnswerProviderUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
        AnswerTimeoutError: status.HTTP_504_GATEWAY_TIMEOUT,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/run", response_model=AnswerRunResponse)
async def run_answer_agent(
    request: AnswerRunRequest,
    current_user: AnswerAccess,
    service: AnswerAgentService = Depends(get_answer_service),
) -> AnswerRunResponse:
    try:
        return await service.run_with_error_logging(current_user.id, request)
    except AnswerAgentError as exc:
        raise _map_answer_error(exc) from exc


@router.get("/config", response_model=AnswerConfigResponse)
def get_answer_config(
    _: AnswerAccess,
    service: AnswerAgentService = Depends(get_answer_service),
) -> AnswerConfigResponse:
    try:
        return service.get_config_summary()
    except AnswerAgentError as exc:
        raise _map_answer_error(exc) from exc
