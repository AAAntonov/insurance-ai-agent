from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import require_any_role, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.knowledge.enums import KnowledgeStatus, KnowledgeType
from app.knowledge.exceptions import KnowledgeError
from app.knowledge.models import Knowledge
from app.knowledge.schemas import (
    KnowledgeApproveRequest,
    KnowledgeListFilters,
    KnowledgeMergeRequest,
    KnowledgeRejectRequest,
    KnowledgeReindexResponse,
    KnowledgeUpdateRequest,
    KnowledgeVersionsResponse,
)
from app.knowledge.service import KnowledgeBaseService, get_knowledge_base_service
from app.storage.exceptions import ConcurrentWriteError

router = APIRouter(prefix="/knowledge")

KnowledgeAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _map_error(exc: KnowledgeError) -> HTTPException:
    from app.knowledge.exceptions import (
        KnowledgeAccessDeniedError,
        KnowledgeDuplicateIdError,
        KnowledgeIndexingError,
        KnowledgeInvalidTransitionError,
        KnowledgeNotFoundError,
        KnowledgeVersionError,
        EmptyMethodologistAnswerError,
        TaskNotReadyForKnowledgeError,
    )

    status_map = {
        KnowledgeNotFoundError: status.HTTP_404_NOT_FOUND,
        KnowledgeAccessDeniedError: status.HTTP_403_FORBIDDEN,
        KnowledgeInvalidTransitionError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        KnowledgeVersionError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        KnowledgeDuplicateIdError: status.HTTP_409_CONFLICT,
        KnowledgeIndexingError: status.HTTP_500_INTERNAL_SERVER_ERROR,
        TaskNotReadyForKnowledgeError: status.HTTP_422_UNPROCESSABLE_ENTITY,
        EmptyMethodologistAnswerError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    }
    code = status_map.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"error_type": exc.error_type, "message": exc.message})


@router.get("")
def list_knowledge(
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
    status_filter: KnowledgeStatus | None = Query(None, alias="status"),
    insurance_type: str | None = None,
    topic: str | None = None,
    knowledge_type: KnowledgeType | None = None,
    author_id: str | None = None,
    search: str | None = None,
    effective_on: str | None = None,
) -> dict:
    try:
        filters = KnowledgeListFilters(
            status=status_filter,
            insurance_type=insurance_type,
            topic=topic,
            knowledge_type=knowledge_type,
            author_id=author_id,
            search=search,
            effective_on=effective_on,
        )
        items = service.list_items(current_user, filters)
        return {"items": [k.model_dump(mode="json") for k in items], "total": len(items)}
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.get("/{knowledge_id}", response_model=Knowledge)
def get_knowledge(
    knowledge_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.get_item(current_user, knowledge_id)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/drafts/from-task/{task_id}")
def create_draft_from_task(
    task_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> dict:
    try:
        draft, agent_output = service.create_draft_from_task(current_user, task_id)
        return {"knowledge": draft.model_dump(mode="json"), "agent_output": agent_output.model_dump(mode="json")}
    except KnowledgeError as exc:
        raise _map_error(exc) from exc
    except ConcurrentWriteError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{knowledge_id}", response_model=Knowledge)
def update_knowledge(
    knowledge_id: str,
    request: KnowledgeUpdateRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.update_item(current_user, knowledge_id, request)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/submit", response_model=Knowledge)
def submit_knowledge(
    knowledge_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.submit(current_user, knowledge_id)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/approve", response_model=Knowledge)
def approve_knowledge(
    knowledge_id: str,
    request: KnowledgeApproveRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.approve(current_user, knowledge_id, request)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/reject", response_model=Knowledge)
def reject_knowledge(
    knowledge_id: str,
    request: KnowledgeRejectRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.reject(current_user, knowledge_id, request)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/archive", response_model=Knowledge)
def archive_knowledge(
    knowledge_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.archive(current_user, knowledge_id)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/new-version", response_model=Knowledge)
def new_version(
    knowledge_id: str,
    request: KnowledgeUpdateRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.new_version(current_user, knowledge_id, request)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/merge", response_model=Knowledge)
def merge_knowledge(
    knowledge_id: str,
    request: KnowledgeMergeRequest,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> Knowledge:
    try:
        return service.merge(current_user, knowledge_id, request)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.get("/{knowledge_id}/versions", response_model=KnowledgeVersionsResponse)
def knowledge_versions(
    knowledge_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> KnowledgeVersionsResponse:
    try:
        return service.get_versions(current_user, knowledge_id)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc


@router.post("/{knowledge_id}/reindex", response_model=KnowledgeReindexResponse)
def reindex_knowledge_item(
    knowledge_id: str,
    current_user: KnowledgeAccess,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> KnowledgeReindexResponse:
    try:
        return service.reindex(current_user, knowledge_id)
    except KnowledgeError as exc:
        raise _map_error(exc) from exc
