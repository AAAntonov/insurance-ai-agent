from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.knowledge.exceptions import (
    KnowledgeAgentDisabledError,
    KnowledgeAgentError,
    KnowledgeEmptyAnswerError,
    KnowledgeMissingPromptError,
    KnowledgeUnknownModelError,
)
from app.agents.knowledge.schemas import KnowledgeConfigResponse, KnowledgeRunRequest, KnowledgeRunResponse
from app.agents.knowledge.service import KnowledgeAgentService, get_knowledge_agent_service
from app.auth.dependencies import require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/agents/knowledge")

KnowledgeAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _map_error(exc: KnowledgeAgentError) -> HTTPException:
    status_map = {
        KnowledgeAgentDisabledError: status.HTTP_403_FORBIDDEN,
        KnowledgeMissingPromptError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        KnowledgeUnknownModelError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        KnowledgeEmptyAnswerError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.post("/run", response_model=KnowledgeRunResponse)
def run_knowledge_agent(
    request: KnowledgeRunRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeAgentService = Depends(get_knowledge_agent_service),
) -> KnowledgeRunResponse:
    try:
        return service.run(current_user.id, request)
    except KnowledgeAgentError as exc:
        raise _map_error(exc) from exc


@router.get("/config", response_model=KnowledgeConfigResponse)
def get_knowledge_config(
    _: KnowledgeAccess,
    service: KnowledgeAgentService = Depends(get_knowledge_agent_service),
) -> KnowledgeConfigResponse:
    try:
        return service.get_config_summary()
    except KnowledgeAgentError as exc:
        raise _map_error(exc) from exc
