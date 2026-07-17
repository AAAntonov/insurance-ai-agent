from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.graph.models import (
    CreateVersionRequest,
    GraphConfig,
    GraphVersionDetail,
    GraphVersionInfo,
    SaveGraphResponse,
    ValidationResult,
)
from app.graph.service import (
    GraphNotFoundError,
    GraphServiceError,
    GraphValidationError,
    create_version,
    get_active_graph,
    get_version,
    list_versions,
    restore_version,
    save_active_graph,
    validate_graph_config,
)

router = APIRouter(prefix="/graphs")

AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


@router.get("/active", response_model=GraphConfig)
def read_active_graph(_: AdminUser) -> GraphConfig:
    try:
        return get_active_graph()
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="active_graph.yaml не найден",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc


@router.put("/active", response_model=SaveGraphResponse)
def update_active_graph(graph: GraphConfig, _: AdminUser) -> SaveGraphResponse:
    try:
        return save_active_graph(graph)
    except GraphValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.result.model_dump(),
        ) from exc
    except GraphServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/validate", response_model=ValidationResult)
def validate_graph_endpoint(graph: GraphConfig, _: AdminUser) -> ValidationResult:
    return validate_graph_config(graph)


@router.post("/versions", response_model=GraphVersionInfo, status_code=status.HTTP_201_CREATED)
def create_graph_version(
    request: CreateVersionRequest,
    current_user: AdminUser,
) -> GraphVersionInfo:
    graph = get_active_graph()
    return create_version(graph, created_by=current_user.id, description=request.description)


@router.get("/versions", response_model=list[GraphVersionInfo])
def get_graph_versions(_: AdminUser) -> list[GraphVersionInfo]:
    return list_versions()


@router.get("/versions/{version_id}", response_model=GraphVersionDetail)
def read_graph_version(version_id: str, _: AdminUser) -> GraphVersionDetail:
    try:
        return get_version(version_id)
    except GraphNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/versions/{version_id}/restore", response_model=SaveGraphResponse)
def restore_graph_version(version_id: str, _: AdminUser) -> SaveGraphResponse:
    try:
        return restore_version(version_id)
    except GraphNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except GraphValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.result.model_dump(),
        ) from exc
