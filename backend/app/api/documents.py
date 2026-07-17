from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.auth.dependencies import require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.documents.exceptions import DocumentError
from app.documents.schemas import DocumentCreateRequest, DocumentPublic, DocumentUpdateRequest
from app.documents.service import (
    archive_document,
    get_document,
    list_documents,
    reindex_document_by_id,
    update_document,
    upload_document,
)

router = APIRouter(prefix="/documents")
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


def _map_error(exc: DocumentError) -> HTTPException:
    mapping = {
        "document_not_found": status.HTTP_404_NOT_FOUND,
        "invalid_file": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "path_traversal": status.HTTP_400_BAD_REQUEST,
        "file_too_large": status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
    }
    code = mapping.get(exc.error_type, status.HTTP_500_INTERNAL_SERVER_ERROR)
    return HTTPException(status_code=code, detail={"code": exc.error_type, "message": exc.message})


@router.get("", response_model=list[DocumentPublic])
def documents_list(
    _: AdminUser,
    status_filter: str | None = None,
    insurance_type: str | None = None,
) -> list[DocumentPublic]:
    return list_documents(status=status_filter, insurance_type=insurance_type)


@router.get("/{document_id}", response_model=DocumentPublic)
def documents_get(document_id: str, _: AdminUser) -> DocumentPublic:
    try:
        return get_document(document_id)
    except DocumentError as exc:
        raise _map_error(exc) from exc


@router.post("", response_model=DocumentPublic, status_code=status.HTTP_201_CREATED)
async def documents_upload(
    user: AdminUser,
    file: UploadFile = File(...),
    title: str = Form(...),
    insurance_type: str = Form(...),
    version: str = Form("1.0"),
    effective_from: str | None = Form(None),
    effective_to: str | None = Form(None),
) -> DocumentPublic:
    from datetime import date

    meta = DocumentCreateRequest(
        title=title,
        insurance_type=insurance_type,
        version=version,
        effective_from=date.fromisoformat(effective_from) if effective_from else None,
        effective_to=date.fromisoformat(effective_to) if effective_to else None,
    )
    try:
        return upload_document(file=file, meta=meta, uploaded_by=user.id)
    except DocumentError as exc:
        raise _map_error(exc) from exc


@router.patch("/{document_id}", response_model=DocumentPublic)
def documents_update(document_id: str, payload: DocumentUpdateRequest, _: AdminUser) -> DocumentPublic:
    try:
        return update_document(document_id, payload)
    except DocumentError as exc:
        raise _map_error(exc) from exc


@router.post("/{document_id}/archive", response_model=DocumentPublic)
def documents_archive(document_id: str, _: AdminUser) -> DocumentPublic:
    try:
        return archive_document(document_id)
    except DocumentError as exc:
        raise _map_error(exc) from exc


@router.post("/{document_id}/reindex")
def documents_reindex(document_id: str, _: AdminUser) -> dict:
    try:
        return reindex_document_by_id(document_id)
    except DocumentError as exc:
        raise _map_error(exc) from exc
