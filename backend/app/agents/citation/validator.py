from app.agents.answer.schemas import Citation
from app.agents.citation.enums import CitationValidationStatus, ClaimValidationStatus
from app.agents.citation.schemas import (
    CitationAgentOutput,
    ClaimValidationItem,
    EnrichedCitationDisplay,
    ValidatedCitationItem,
)
from app.core.config import get_config
from app.retrieval.models import RetrievalSource, SourceType


def fragment_in_source(fragment: str, source_text: str) -> bool:
    frag = " ".join(fragment.split()).strip().lower()
    src = " ".join(source_text.split()).strip().lower()
    if not frag:
        return False
    if frag in src:
        return True
    words = frag.split()
    if len(words) >= 3:
        return " ".join(words[: min(8, len(words))]) in src
    return len(words) == 1 and words[0] in src.split()


def _metadata_issues(citation: Citation, source: RetrievalSource, *, strict: bool) -> list[str]:
    issues: list[str] = []
    if citation.source_type != source.source_type:
        issues.append("source_type не совпадает с источником")
    if citation.version != source.version:
        issues.append("version не совпадает с источником")
    if citation.page is not None and source.page is not None and citation.page != source.page:
        issues.append("page не совпадает с источником")
    if citation.article and source.article and citation.article != source.article:
        issues.append("article не совпадает с источником")
    if citation.paragraph and source.paragraph and citation.paragraph != source.paragraph:
        issues.append("paragraph не совпадает с источником")
    if citation.document_id and source.document_id and citation.document_id != source.document_id:
        issues.append("document_id не совпадает с источником")
    if citation.knowledge_id and source.knowledge_id and citation.knowledge_id != source.knowledge_id:
        issues.append("knowledge_id не совпадает с источником")
    if strict and issues:
        return issues
    return issues


def _build_display_label(citation: Citation, source: RetrievalSource) -> str:
    if source.source_type == SourceType.KNOWLEDGE:
        label = f"Разъяснение методолога: {source.title}, версия {source.version}"
        if source.effective_from:
            label += f", действует с {source.effective_from}"
        return label
    parts = [source.title, f"версия {source.version}"]
    if citation.paragraph or source.paragraph:
        parts.append(f"пункт {citation.paragraph or source.paragraph}")
    if citation.page is not None or source.page is not None:
        parts.append(f"страница {citation.page or source.page}")
    return ", ".join(parts)


def validate_citations(
    *,
    citations: list[Citation],
    sources: list[RetrievalSource],
    insurance_type: str,
    unsupported_claims_count: int,
    answer_needs_methodologist: bool,
) -> CitationAgentOutput:
    cfg = get_config().storage.citation
    source_map = {s.source_id: s for s in sources}
    validated: list[ValidatedCitationItem] = []
    enriched: list[EnrichedCitationDisplay] = []
    warnings: list[str] = []

    verified = partial = invalid = 0

    for cite in citations:
        issues: list[str] = []
        source = source_map.get(cite.source_id)
        if source is None:
            status = CitationValidationStatus.INVALID
            issues.append(f"source_id не найден: {cite.source_id}")
        elif source.insurance_type != insurance_type:
            status = CitationValidationStatus.INVALID
            issues.append("insurance_type источника не совпадает")
        elif not fragment_in_source(cite.quoted_fragment, source.text):
            status = CitationValidationStatus.INVALID
            issues.append("quoted_fragment не найден в тексте источника")
        else:
            meta_issues = _metadata_issues(cite, source, strict=cfg.require_metadata_match)
            if meta_issues:
                status = CitationValidationStatus.PARTIALLY_VALID
                issues.extend(meta_issues)
            else:
                status = CitationValidationStatus.VALID

        if status == CitationValidationStatus.VALID:
            verified += 1
        elif status == CitationValidationStatus.PARTIALLY_VALID:
            partial += 1
        else:
            invalid += 1

        display = _build_display_label(cite, source) if source else cite.title
        validated.append(
            ValidatedCitationItem(
                citation_id=cite.citation_id,
                validation_status=status,
                issues=issues,
                citation=cite,
                display_label=display,
            )
        )
        enriched.append(
            EnrichedCitationDisplay(
                citation_id=cite.citation_id,
                source_type=cite.source_type,
                title=cite.title,
                version=cite.version,
                page=cite.page,
                section=cite.section,
                article=cite.article,
                paragraph=cite.paragraph,
                quoted_fragment=cite.quoted_fragment,
                file_path=source.file_path if source else None,
                author_id=(source.metadata.get("author_id") if source else None),
                effective_from=cite.effective_from,
                effective_to=cite.effective_to,
                linked_document_id=source.document_id if source and source.source_type == SourceType.KNOWLEDGE else None,
                validation_status=status,
                display_label=display,
            )
        )

    claim_map: dict[str, list[str]] = {}
    for item in validated:
        for claim_id in item.citation.claim_ids:
            claim_map.setdefault(claim_id, []).append(item.citation.source_id)

    claim_validations: list[ClaimValidationItem] = []
    for claim_id, source_ids in claim_map.items():
        related = [v for v in validated if claim_id in v.citation.claim_ids]
        if any(r.validation_status == CitationValidationStatus.VALID for r in related):
            claim_validations.append(
                ClaimValidationItem(
                    claim_id=claim_id,
                    status=ClaimValidationStatus.VERIFIED,
                    source_ids=list(dict.fromkeys(source_ids)),
                )
            )
        elif any(r.validation_status == CitationValidationStatus.PARTIALLY_VALID for r in related):
            claim_validations.append(
                ClaimValidationItem(
                    claim_id=claim_id,
                    status=ClaimValidationStatus.PARTIAL,
                    source_ids=list(dict.fromkeys(source_ids)),
                    issues=["Метаданные citation частично не совпадают"],
                )
            )
        else:
            claim_validations.append(
                ClaimValidationItem(
                    claim_id=claim_id,
                    status=ClaimValidationStatus.UNVERIFIED,
                    source_ids=list(dict.fromkeys(source_ids)),
                    issues=["Citation не прошла проверку"],
                )
            )

    if unsupported_claims_count:
        warnings.append(f"Answer содержит {unsupported_claims_count} unsupported_claim(s)")
    if answer_needs_methodologist:
        warnings.append("Answer Agent рекомендовал эскалацию методологу")

    if not citations:
        overall = CitationValidationStatus.INVALID
        warnings.append("Citations отсутствуют")
    elif invalid == len(citations):
        overall = CitationValidationStatus.INVALID
    elif invalid > 0 or partial > 0 or unsupported_claims_count > 0:
        overall = CitationValidationStatus.PARTIALLY_VALID
    elif verified >= cfg.min_valid_citations_for_valid:
        overall = CitationValidationStatus.VALID
    else:
        overall = CitationValidationStatus.PARTIALLY_VALID
        warnings.append("Недостаточно полностью валидных citations")

    needs_methodologist = (
        overall != CitationValidationStatus.VALID
        or unsupported_claims_count > 0
        or answer_needs_methodologist
        or invalid > 0
    )

    summary = (
        f"Проверено {len(citations)} citations: "
        f"valid={verified}, partial={partial}, invalid={invalid}"
    )

    return CitationAgentOutput(
        validation_status=overall,
        insurance_type=insurance_type,
        validated_citations=validated,
        claim_validations=claim_validations,
        enriched_citations=enriched,
        verified_citations_count=verified,
        partial_citations_count=partial,
        invalid_citations_count=invalid,
        needs_methodologist=needs_methodologist,
        warnings=warnings,
        summary=summary,
    )
