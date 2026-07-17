from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.agents.retrieval.schemas import (
    RetrievalConfigResponse,
    RetrievalRunRequest,
    RetrievalRunResponse,
)
from app.agents.retrieval.service import RetrievalAgentService, get_retrieval_service
from app.api.retrieval_index import RetrievalAccess, _map_error
from app.retrieval.exceptions import RetrievalError

router = APIRouter(prefix="/agents/retrieval")


@router.post("/run", response_model=RetrievalRunResponse)
async def run_retrieval_agent(
    request: RetrievalRunRequest,
    current_user: RetrievalAccess,
    service: RetrievalAgentService = Depends(get_retrieval_service),
) -> RetrievalRunResponse:
    try:
        return service.run_with_error_logging(current_user.id, request)
    except RetrievalError as exc:
        raise _map_error(exc) from exc


@router.get("/config", response_model=RetrievalConfigResponse)
def get_retrieval_config(
    _: RetrievalAccess,
    service: RetrievalAgentService = Depends(get_retrieval_service),
) -> RetrievalConfigResponse:
    try:
        return service.get_config_summary()
    except RetrievalError as exc:
        raise _map_error(exc) from exc
