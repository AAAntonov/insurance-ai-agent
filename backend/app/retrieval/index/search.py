import re
from datetime import date

import numpy as np

from app.core.config import get_config
from app.retrieval.effectiveness import is_effective
from app.retrieval.exceptions import IndexNotFoundError
from app.retrieval.models import (
    ChunkRecord,
    RetrievalAgentOutput,
    RetrievalFilters,
    RetrievalSource,
    SearchMode,
    SourceType,
)
from app.retrieval.index.store import (
    get_embeddings_provider_instance,
    index_exists,
    load_chunks,
    load_faiss_index,
    load_manifest,
)


def keyword_score(query: str, text: str) -> float:
    q_tokens = set(re.findall(r"\w+", query.lower()))
    t_tokens = set(re.findall(r"\w+", text.lower()))
    if not q_tokens:
        return 0.0
    return len(q_tokens & t_tokens) / len(q_tokens)


def _passes_filters(chunk: ChunkRecord, filters: RetrievalFilters, insurance_type: str, source_types: list[SourceType]) -> bool:
    if chunk.source_type not in source_types:
        return False
    if chunk.insurance_type != insurance_type:
        return False
    if filters.document_id and chunk.source_type == SourceType.DOCUMENT and chunk.source_id != filters.document_id:
        return False
    if filters.knowledge_id and chunk.source_type == SourceType.KNOWLEDGE and chunk.source_id != filters.knowledge_id:
        return False
    if filters.version and chunk.version != filters.version:
        return False
    status = filters.status or "active"
    if chunk.status != status:
        return False
    as_of = filters.as_of_date or date.today()
    if not is_effective(
        status=chunk.status,
        effective_from=chunk.effective_from,
        effective_to=chunk.effective_to,
        as_of=as_of,
    ):
        return False
    return True


def search(
    *,
    query: str,
    insurance_type: str,
    max_results: int,
    search_mode: SearchMode,
    source_types: list[SourceType],
    filters: RetrievalFilters,
) -> RetrievalAgentOutput:
    if not index_exists():
        raise IndexNotFoundError("Индекс не найден. Выполните переиндексацию.")

    config = get_config()
    chunks = load_chunks()
    manifest = load_manifest()
    faiss_index = load_faiss_index()

    candidates = [
        (i, c)
        for i, c in enumerate(chunks)
        if _passes_filters(c, filters, insurance_type, source_types)
    ]
    warnings: list[str] = []
    if not candidates:
        return RetrievalAgentOutput(
            query=query,
            insurance_type=insurance_type,
            sources=[],
            total_candidates=0,
            returned_count=0,
            search_mode=search_mode,
            sufficient_evidence=False,
            evidence_summary="Кандидаты не найдены",
            warnings=["Нет результатов после фильтрации"],
        )

    idx_map = [i for i, _ in candidates]
    filtered_chunks = [c for _, c in candidates]

    semantic_scores = np.zeros(len(filtered_chunks), dtype=np.float32)
    if search_mode in (SearchMode.SEMANTIC, SearchMode.HYBRID):
        provider = get_embeddings_provider_instance()
        q_vec = provider.embed_query(query).reshape(1, -1).astype(np.float32)
        all_vectors = np.vstack([faiss_index.reconstruct(i) for i in idx_map]).astype(np.float32)
        semantic_scores = (all_vectors @ q_vec.T).flatten()

    keyword_scores = np.array(
        [keyword_score(query, c.text) for c in filtered_chunks], dtype=np.float32
    )

    if search_mode == SearchMode.SEMANTIC:
        combined = semantic_scores
    elif search_mode == SearchMode.KEYWORD:
        combined = keyword_scores
    else:
        sw = config.storage.hybrid_search.semantic_weight
        kw = config.storage.hybrid_search.keyword_weight
        combined = sw * semantic_scores + kw * keyword_scores

    order = np.argsort(-combined)
    top = order[:max_results]

    sources: list[RetrievalSource] = []
    for rank in top:
        chunk = filtered_chunks[int(rank)]
        score = float(combined[int(rank)])
        sources.append(
            RetrievalSource(
                source_id=chunk.chunk_id,
                source_type=chunk.source_type,
                title=chunk.title,
                document_id=chunk.source_id if chunk.source_type == SourceType.DOCUMENT else None,
                knowledge_id=chunk.source_id if chunk.source_type == SourceType.KNOWLEDGE else None,
                insurance_type=chunk.insurance_type,
                section=chunk.section,
                article=chunk.article,
                paragraph=chunk.paragraph,
                page=chunk.page,
                text=chunk.text,
                score=round(score, 4),
                version=chunk.version,
                effective_from=chunk.effective_from,
                effective_to=chunk.effective_to,
                status=chunk.status,
                file_path=chunk.file_path,
                metadata=chunk.metadata,
            )
        )

    evidence_cfg = config.storage.evidence
    sufficient = (
        len(sources) >= evidence_cfg.min_sources
        and any(s.score >= evidence_cfg.min_score and s.text.strip() for s in sources)
        and not all(s.status != "active" for s in sources)
    )
    if not sufficient:
        warnings.append("Недостаточно доказательств по порогам конфигурации")

    return RetrievalAgentOutput(
        query=query,
        insurance_type=insurance_type,
        sources=sources,
        total_candidates=len(filtered_chunks),
        returned_count=len(sources),
        search_mode=search_mode,
        sufficient_evidence=sufficient,
        evidence_summary=(
            f"Найдено {len(sources)} источников из {len(filtered_chunks)} кандидатов"
        ),
        warnings=warnings,
    )
