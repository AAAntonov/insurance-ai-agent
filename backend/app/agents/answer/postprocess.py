import uuid

from app.agents.answer.enums import AnswerStatus
from app.agents.answer.exceptions import AnswerInvalidCitationError, AnswerUnknownSourceIdError
from app.agents.answer.schemas import AnswerAgentInput, AnswerAgentOutput, AnswerLLMOutput, Citation
from app.core.config import get_config
from app.retrieval.models import RetrievalSource


def _fragment_in_source(fragment: str, source_text: str) -> bool:
    frag = " ".join(fragment.split()).strip().lower()
    src = " ".join(source_text.split()).strip().lower()
    if not frag:
        return False
    if frag in src:
        return True
    words = frag.split()
    if len(words) >= 3:
        return " ".join(words[: min(8, len(words))]) in src
    return False


def _normalize_citation(
    citation: Citation,
    source_map: dict[str, RetrievalSource],
    max_fragment: int,
) -> Citation:
    source = source_map.get(citation.source_id)
    if source is None:
        raise AnswerUnknownSourceIdError(
            f"Неизвестный source_id в citation: {citation.source_id}"
        )

    fragment = citation.quoted_fragment.strip()
    if len(fragment) > max_fragment:
        fragment = fragment[:max_fragment].rstrip() + "…"

    if fragment and not _fragment_in_source(fragment, source.text):
        raise AnswerInvalidCitationError(
            f"quoted_fragment не найден в источнике {citation.source_id}"
        )

    claim_ids = citation.claim_ids or [f"claim_{uuid.uuid4().hex[:8]}"]

    return Citation(
        citation_id=citation.citation_id or f"cite_{uuid.uuid4().hex[:8]}",
        source_id=source.source_id,
        source_type=source.source_type,
        title=source.title,
        document_id=source.document_id,
        knowledge_id=source.knowledge_id,
        page=source.page,
        section=source.section or citation.section,
        article=source.article or citation.article,
        paragraph=source.paragraph or citation.paragraph,
        version=source.version,
        effective_from=source.effective_from,
        effective_to=source.effective_to,
        quoted_fragment=fragment or source.text[:max_fragment],
        claim_ids=claim_ids,
    )


def postprocess_answer_output(
    llm_output: AnswerLLMOutput,
    agent_input: AnswerAgentInput,
    *,
    used_sources: list[RetrievalSource],
) -> AnswerAgentOutput:
    source_map = {s.source_id: s for s in agent_input.retrieval_result.sources}
    max_fragment = get_config().storage.answer.max_quoted_fragment_length

    for sid in llm_output.used_source_ids:
        if sid not in source_map:
            raise AnswerUnknownSourceIdError(f"Неизвестный source_id в ответе: {sid}")

    citations: list[Citation] = []
    for raw in llm_output.citations:
        citations.append(_normalize_citation(raw, source_map, max_fragment))

    status = llm_output.status
    warnings = list(llm_output.warnings)
    needs_methodologist = llm_output.needs_methodologist

    if llm_output.unsupported_claims and status == AnswerStatus.ANSWERED:
        warnings.append("Обнаружены выводы без подтверждённых источников")
        needs_methodologist = True

    if llm_output.assumptions and status == AnswerStatus.ANSWERED:
        needs_methodologist = needs_methodologist or any(
            "существен" in a.lower() for a in llm_output.assumptions
        )

    return AnswerAgentOutput(
        answer=llm_output.answer.strip(),
        short_answer=llm_output.short_answer.strip(),
        status=status,
        insurance_type=agent_input.insurance_type,
        topic=llm_output.topic or agent_input.topic,
        citations=citations,
        used_source_ids=llm_output.used_source_ids,
        unsupported_claims=llm_output.unsupported_claims,
        assumptions=llm_output.assumptions,
        needs_methodologist=needs_methodologist,
        follow_up_question=llm_output.follow_up_question,
        warnings=warnings,
    )


def build_insufficient_evidence_output(agent_input: AnswerAgentInput) -> AnswerAgentOutput:
    warnings = list(agent_input.retrieval_result.warnings)
    if not agent_input.retrieval_result.sources:
        warnings.append("Источники не найдены")
    else:
        warnings.append("Недостаточно доказательств для уверенного ответа")

    return AnswerAgentOutput(
        answer=(
            "Недостаточно данных для формирования ответа на основании доступных материалов.\n\n"
            "Рекомендуется уточнить вопрос или обратиться к методологу."
        ),
        short_answer="Недостаточно данных для ответа на основании переданных источников.",
        status=AnswerStatus.INSUFFICIENT_EVIDENCE,
        insurance_type=agent_input.insurance_type,
        topic=agent_input.topic,
        citations=[],
        used_source_ids=[],
        unsupported_claims=[],
        assumptions=[],
        needs_methodologist=True,
        follow_up_question=None,
        warnings=warnings,
    )
