import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from app.core.config import get_config
from app.core.paths import get_data_dir, get_project_root
from app.retrieval.chunking import chunk_document, chunk_knowledge, file_hash
from app.retrieval.exceptions import DocumentNotFoundError
from app.retrieval.index.store import index_exists, load_chunks, save_index, get_embeddings_provider_instance
from app.retrieval.models import ChunkRecord, DocumentRecord, KnowledgeRecord, SourceType
from app.retrieval.readers.factory import read_document
from app.storage.json_store import read_json, write_json


def _load_documents() -> list[DocumentRecord]:
    raw = read_json(get_data_dir() / "documents.json")
    return [DocumentRecord.model_validate(item) for item in raw] if isinstance(raw, list) else []


def _load_knowledge() -> list[KnowledgeRecord]:
    raw = read_json(get_data_dir() / "knowledge.json")
    return [KnowledgeRecord.model_validate(item) for item in raw] if isinstance(raw, list) else []


def _save_documents(docs: list[DocumentRecord]) -> None:
    write_json(get_data_dir() / "documents.json", [d.model_dump(mode="json") for d in docs])


def _chunks_for_document(doc: DocumentRecord, root: Path) -> tuple[list[ChunkRecord], str | None]:
    path = root / doc.file_path
    if not path.exists():
        return [], f"Файл не найден: {doc.file_path}"
    try:
        current_hash = file_hash(path)
        extracted = read_document(path, doc.file_type)
        chunks: list[ChunkRecord] = []
        for ins in doc.insurance_types:
            chunks.extend(
                chunk_document(
                    source_id=doc.id,
                    source_type=SourceType.DOCUMENT,
                    title=doc.title,
                    insurance_type=ins,
                    extracted=extracted,
                    version=doc.version,
                    effective_from=doc.effective_from,
                    effective_to=doc.effective_to,
                    status=doc.status,
                    file_path=doc.file_path,
                    file_hash=current_hash,
                )
            )
        return chunks, None
    except Exception as exc:
        return [], f"{doc.id}: {exc}"


def rebuild_index(document_ids: list[str] | None = None) -> dict:
    docs = _load_documents()
    knowledge = _load_knowledge()
    root = get_project_root()
    now = datetime.now(UTC).isoformat()
    errors: list[str] = []
    all_chunks: list[ChunkRecord] = []

    if document_ids:
        target_ids = set(document_ids)
        docs = [d for d in docs if d.id in target_ids]
        if index_exists():
            all_chunks = [
                c for c in load_chunks()
                if not (c.source_type == SourceType.DOCUMENT and c.source_id in target_ids)
            ]
    else:
        existing_by_source: dict[str, list[ChunkRecord]] = {}
        if index_exists():
            for c in load_chunks():
                existing_by_source.setdefault(c.source_id, []).append(c)

        for doc in docs:
            if doc.status != "active":
                continue
            path = root / doc.file_path
            if not path.exists():
                errors.append(f"Файл не найден: {doc.file_path}")
                continue
            current_hash = file_hash(path)
            if doc.file_hash == current_hash and doc.id in existing_by_source:
                all_chunks.extend(existing_by_source[doc.id])
                continue
            new_chunks, err = _chunks_for_document(doc, root)
            if err:
                errors.append(err)
            else:
                all_chunks.extend(new_chunks)
                doc.file_hash = current_hash
                doc.indexed_at = now
                doc.updated_at = now

        for kn in knowledge:
            if kn.status != "active":
                continue
            for ins in kn.insurance_types:
                all_chunks.extend(
                    chunk_knowledge(
                        record_id=kn.id,
                        title=kn.title,
                        text=kn.text,
                        insurance_type=ins,
                        article=kn.article,
                        paragraph=kn.paragraph,
                        version=kn.version,
                        effective_from=kn.effective_from,
                        effective_to=kn.effective_to,
                        status=kn.status,
                    )
                )
        _save_documents(docs)

    if document_ids:
        for doc in docs:
            if doc.status != "active":
                continue
            new_chunks, err = _chunks_for_document(doc, root)
            if err:
                errors.append(err)
            else:
                all_chunks.extend(new_chunks)
                path = root / doc.file_path
                if path.exists():
                    doc.file_hash = file_hash(path)
                doc.indexed_at = now
                doc.updated_at = now
        _save_documents(docs)

    dim = get_config().storage.embeddings.dimensions
    if not all_chunks:
        manifest = save_index([], np.zeros((0, dim), dtype=np.float32), errors)
        return manifest.model_dump(mode="json")

    provider = get_embeddings_provider_instance()
    embeddings = provider.embed_texts([c.text for c in all_chunks])
    manifest = save_index(all_chunks, embeddings, errors)
    return manifest.model_dump(mode="json")


def reindex_document(document_id: str) -> dict:
    if not any(d.id == document_id for d in _load_documents()):
        raise DocumentNotFoundError(f"Документ не найден: {document_id}")
    return rebuild_index(document_ids=[document_id])


def reindex_knowledge(knowledge_id: str) -> dict:
    from app.knowledge.store import load_knowledge_items

    items = load_knowledge_items()
    kn = next((k for k in items if k.id == knowledge_id), None)
    if kn is None:
        raise DocumentNotFoundError(f"Знание не найдено: {knowledge_id}")

    now = datetime.now(UTC).isoformat()
    errors: list[str] = []
    all_chunks: list[ChunkRecord] = []

    if index_exists():
        all_chunks = [
            c for c in load_chunks()
            if not (c.source_type == SourceType.KNOWLEDGE and c.source_id == knowledge_id)
        ]
    else:
        return rebuild_index()

    if kn.status.value == "active":
        for ins in kn.insurance_types:
            all_chunks.extend(
                chunk_knowledge(
                    record_id=kn.id,
                    title=kn.title,
                    text=kn.text,
                    insurance_type=ins,
                    article=kn.article,
                    paragraph=kn.paragraph,
                    version=kn.version,
                    effective_from=kn.effective_from,
                    effective_to=kn.effective_to,
                    status=kn.status.value,
                )
            )

    dim = get_config().storage.embeddings.dimensions
    if not all_chunks:
        manifest = save_index([], np.zeros((0, dim), dtype=np.float32), errors)
        return manifest.model_dump(mode="json")

    provider = get_embeddings_provider_instance()
    embeddings = provider.embed_texts([c.text for c in all_chunks])
    manifest = save_index(all_chunks, embeddings, errors)
    manifest_dict = manifest.model_dump(mode="json")
    manifest_dict["knowledge_id"] = knowledge_id
    manifest_dict["indexed_at"] = now
    return manifest_dict
