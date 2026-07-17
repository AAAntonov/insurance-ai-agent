from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.retrieval.schemas import (
    RetrievalConfigResponse,
    RetrievalRunRequest,
    RetrievalRunResponse,
    RetrievalSearchRequest,
)
from app.agents.retrieval.service import RetrievalAgentService, get_retrieval_service
from app.auth.dependencies import require_any_role, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.retrieval.exceptions import RetrievalError
from app.retrieval.index.builder import rebuild_index, reindex_document
from app.retrieval.index.store import index_exists, is_mock_mode, load_manifest
from app.retrieval.models import IndexStatusResponse

router = APIRouter(prefix="/retrieval")

RetrievalAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


def _map_error(exc: RetrievalError) -> HTTPException:
    mapping = {
        "index_not_found": status.HTTP_404_NOT_FOUND,
        "empty_question": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "invalid_route": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "unknown_insurance_type": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "agent_disabled": status.HTTP_403_FORBIDDEN,
    }
    code = mapping.get(exc.error_type, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.get("/index/status", response_model=IndexStatusResponse)
def index_status(_: AdminUser) -> IndexStatusResponse:
    if not index_exists():
        return IndexStatusResponse(index_exists=False, mock_mode=is_mock_mode())
    manifest = load_manifest()
    return IndexStatusResponse(
        index_version=manifest.index_version,
        indexed_at=manifest.indexed_at,
        document_count=manifest.document_count,
        knowledge_count=manifest.knowledge_count,
        chunk_count=manifest.chunk_count,
        errors=manifest.errors,
        index_exists=True,
        mock_mode=is_mock_mode(),
    )


@router.post("/index/rebuild")
def index_rebuild(_: AdminUser) -> dict:
    try:
        return rebuild_index()
    except RetrievalError as exc:
        raise _map_error(exc) from exc


@router.post("/index/documents/{document_id}")
def index_document(document_id: str, _: AdminUser) -> dict:
    try:
        return reindex_document(document_id)
    except RetrievalError as exc:
        raise _map_error(exc) from exc


@router.post("/search")
def test_search(
    request: RetrievalSearchRequest,
    _: RetrievalAccess,
    service: RetrievalAgentService = Depends(get_retrieval_service),
):
    try:
        return service.test_search(request)
    except RetrievalError as exc:
        raise _map_error(exc) from exc
