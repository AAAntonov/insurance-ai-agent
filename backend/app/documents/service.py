from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_config
from app.core.paths import get_data_dir, get_documents_dir, get_project_root
from app.documents.exceptions import (
    DocumentNotFoundError,
    FileTooLargeError,
    InvalidFileError,
    PathTraversalError,
)
from app.documents.schemas import DocumentCreateRequest, DocumentPublic, DocumentRecord, DocumentUpdateRequest
from app.retrieval.chunking import file_hash
from app.retrieval.index.builder import reindex_document
from app.storage.json_store import file_lock, read_json, write_json

ALLOWED_EXTENSIONS = {"pdf", "docx", "md", "txt"}
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _documents_path() -> Path:
    return get_data_dir() / "documents.json"


def _load_all() -> list[DocumentRecord]:
    raw = read_json(_documents_path())
    if not isinstance(raw, list):
        return []
    return [DocumentRecord.model_validate(item) for item in raw]


def _save_all(docs: list[DocumentRecord]) -> None:
    write_json(_documents_path(), [d.model_dump(mode="json") for d in docs])


def _safe_filename(name: str) -> str:
    base = Path(name).name
    safe = re.sub(r"[^\w.\-]", "_", base)
    return safe or "upload.bin"


def _validate_insurance_type(insurance_type: str) -> str:
    config = get_config()
    ids = {t.id for t in config.insurance_types.insurance_types}
    if insurance_type not in ids:
        raise InvalidFileError(f"Неизвестный тип страхования: {insurance_type}")
    return insurance_type


def list_documents(*, status: str | None = None, insurance_type: str | None = None) -> list[DocumentPublic]:
    docs = _load_all()
    if status:
        docs = [d for d in docs if d.status == status]
    if insurance_type:
        docs = [d for d in docs if insurance_type in d.insurance_types]
    return [DocumentPublic.from_record(d) for d in sorted(docs, key=lambda x: x.updated_at, reverse=True)]


def get_document(document_id: str) -> DocumentPublic:
    for doc in _load_all():
        if doc.id == document_id:
            return DocumentPublic.from_record(doc)
    raise DocumentNotFoundError(f"Документ не найден: {document_id}")


def upload_document(
    *,
    file: UploadFile,
    meta: DocumentCreateRequest,
    uploaded_by: str,
) -> DocumentPublic:
    if not file.filename:
        raise InvalidFileError("Имя файла обязательно")

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidFileError(f"Формат не поддерживается. Допустимо: {', '.join(sorted(ALLOWED_EXTENSIONS))}")

    insurance_type = _validate_insurance_type(meta.insurance_type)
    content = file.file.read()
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError(f"Файл превышает {MAX_FILE_SIZE_BYTES // (1024 * 1024)} МБ")

    config = get_config()
    subdir = next(
        (t.documents_subdir for t in config.insurance_types.insurance_types if t.id == insurance_type),
        insurance_type,
    )
    docs_root = get_documents_dir() / subdir
    docs_root.mkdir(parents=True, exist_ok=True)

    safe_name = _safe_filename(file.filename)
    doc_id = f"doc-{insurance_type}-{uuid.uuid4().hex[:8]}"
    rel_path = Path("documents") / subdir / f"{doc_id}_{safe_name}"
    abs_path = get_project_root() / rel_path

    if ".." in str(rel_path) or not str(abs_path.resolve()).startswith(str(get_project_root().resolve())):
        raise PathTraversalError("Недопустимый путь файла")

    abs_path.write_bytes(content)
    now = _now_iso()
    record = DocumentRecord(
        id=doc_id,
        title=meta.title.strip() or safe_name,
        insurance_types=[insurance_type],
        file_path=str(rel_path).replace("\\", "/"),
        file_type=ext,
        version=meta.version,
        status="active",
        effective_from=meta.effective_from,
        effective_to=meta.effective_to,
        uploaded_at=now,
        updated_at=now,
        file_hash=file_hash(abs_path),
        indexed_at=None,
        metadata={"uploaded_by": uploaded_by},
    )

    with file_lock(_documents_path()):
        docs = _load_all()
        docs.append(record)
        _save_all(docs)

    return DocumentPublic.from_record(record)


def update_document(document_id: str, payload: DocumentUpdateRequest) -> DocumentPublic:
    with file_lock(_documents_path()):
        docs = _load_all()
        for i, doc in enumerate(docs):
            if doc.id != document_id:
                continue
            updated = doc.model_copy(
                update={
                    k: v
                    for k, v in payload.model_dump(exclude_unset=True).items()
                    if v is not None
                }
            )
            updated.updated_at = _now_iso()
            docs[i] = updated
            _save_all(docs)
            return DocumentPublic.from_record(updated)
    raise DocumentNotFoundError(f"Документ не найден: {document_id}")


def archive_document(document_id: str) -> DocumentPublic:
    return update_document(document_id, DocumentUpdateRequest(status="archived"))


def reindex_document_by_id(document_id: str) -> dict:
    get_document(document_id)
    result = reindex_document(document_id)
    now = _now_iso()
    with file_lock(_documents_path()):
        docs = _load_all()
        for i, doc in enumerate(docs):
            if doc.id == document_id:
                path = get_project_root() / doc.file_path
                docs[i] = doc.model_copy(update={"indexed_at": now, "file_hash": file_hash(path) if path.exists() else doc.file_hash})
                _save_all(docs)
                break
    return result
