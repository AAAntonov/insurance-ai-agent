import hashlib
import re
import uuid

from app.core.config import get_config
from app.retrieval.models import ChunkRecord, SourceType
from app.retrieval.readers.base import ExtractedDocument


def chunk_document(
    *,
    source_id: str,
    source_type: SourceType,
    title: str,
    insurance_type: str,
    extracted: ExtractedDocument,
    version: str,
    effective_from: str | None,
    effective_to: str | None,
    status: str,
    file_path: str | None,
    file_hash: str | None,
) -> list[ChunkRecord]:
    config = get_config()
    chunk_size = config.storage.rag.chunk_size
    overlap = config.storage.rag.chunk_overlap
    max_chunks = config.storage.rag.max_chunks_per_document

    chunks: list[ChunkRecord] = []
    for page in extracted.pages:
        text = page.text.strip()
        if not text:
            continue
        parts = _split_with_overlap(text, chunk_size, overlap)
        for idx, part in enumerate(parts):
            if len(chunks) >= max_chunks:
                return chunks
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{source_id}_{len(chunks)}",
                    source_id=source_id,
                    source_type=source_type,
                    title=title,
                    insurance_type=insurance_type,
                    text=part,
                    page=page.page,
                    section=page.section,
                    article=page.article,
                    paragraph=page.paragraph,
                    version=version,
                    effective_from=effective_from,
                    effective_to=effective_to,
                    status=status,
                    file_path=file_path,
                    file_hash=file_hash,
                    chunk_index=len(chunks),
                )
            )
    return chunks


def chunk_knowledge(
    *,
    record_id: str,
    title: str,
    text: str,
    insurance_type: str,
    article: str | None,
    paragraph: str | None,
    version: str,
    effective_from: str | None,
    effective_to: str | None,
    status: str,
) -> list[ChunkRecord]:
    config = get_config()
    chunk_size = config.storage.rag.chunk_size
    overlap = config.storage.rag.chunk_overlap
    parts = _split_with_overlap(text, chunk_size, overlap)
    chunks: list[ChunkRecord] = []
    for idx, part in enumerate(parts):
        chunks.append(
            ChunkRecord(
                chunk_id=f"{record_id}_{idx}",
                source_id=record_id,
                source_type=SourceType.KNOWLEDGE,
                title=title,
                insurance_type=insurance_type,
                text=part,
                article=article,
                paragraph=paragraph,
                version=version,
                effective_from=effective_from,
                effective_to=effective_to,
                status=status,
                chunk_index=idx,
            )
        )
    return chunks


def _split_with_overlap(text: str, size: int, overlap: int) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text]
    parts: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= size:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                parts.append(current)
            if len(para) <= size:
                current = para
            else:
                start = 0
                while start < len(para):
                    parts.append(para[start : start + size])
                    start += max(size - overlap, 1)
                current = ""
    if current:
        parts.append(current)
    return parts or [text[:size]]


def file_hash(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()
