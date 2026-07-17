from app.knowledge.schemas import (
    DuplicateCandidateOut,
    ExtractedSource,
    KnowledgeAgentInput,
    KnowledgeAgentOutput,
)
from app.core.config import get_config
from app.knowledge.duplicates import find_duplicates, recommend_action
from app.knowledge.enums import KnowledgeType, RecommendedAction


def process_knowledge(agent_input: KnowledgeAgentInput, *, mock_mode: bool = True) -> KnowledgeAgentOutput:
    answer = agent_input.methodologist_answer
    kcfg = get_config().knowledge.knowledge
    warnings: list[str] = []

    title = answer.knowledge_candidate_title or f"Экспертное знание: {agent_input.topic or agent_input.insurance_type}"
    text = answer.answer.strip()
    short_summary = answer.knowledge_candidate_summary or answer.short_answer or text[:200]

    if answer.is_expert_opinion:
        warnings.append("Это экспертное разъяснение, а не нормативный документ")
        knowledge_type = KnowledgeType.EXPERT_EXPLANATION
    else:
        knowledge_type = KnowledgeType(kcfg.default_knowledge_type)

    extracted_sources: list[ExtractedSource] = []
    for src in agent_input.methodologist_sources:
        extracted_sources.append(
            ExtractedSource(
                source_id=src.source_id,
                source_type=src.source_type,
                title=src.title,
                document_id=src.document_id,
                page=src.page,
                article=src.article,
                paragraph=src.paragraph,
            )
        )
        if src.manual:
            warnings.append(f"Ручной источник: {src.title}")

    tags = [agent_input.insurance_type]
    if agent_input.topic:
        tags.append(agent_input.topic)

    duplicates = find_duplicates(
        candidate_title=title,
        candidate_text=text,
        insurance_types=[agent_input.insurance_type],
        duplicate_threshold=kcfg.duplicate_threshold,
    )
    dup_out = [DuplicateCandidateOut(**d.model_dump()) for d in duplicates]

    action, target_id = recommend_action(
        duplicates,
        merge_threshold=kcfg.merge_threshold,
        update_threshold=kcfg.update_threshold,
    )

    if not mock_mode:
        warnings.append("Real LLM mode: дополнительная проверка не реализована на этом этапе")

    return KnowledgeAgentOutput(
        candidate_title=title,
        candidate_text=text,
        short_summary=short_summary,
        insurance_types=[agent_input.insurance_type],
        topic=agent_input.topic,
        knowledge_type=knowledge_type,
        extracted_sources=extracted_sources,
        tags=tags,
        duplicate_candidates=dup_out,
        recommended_action=action,
        target_knowledge_id=target_id,
        effective_from=None,
        effective_to=None,
        warnings=warnings,
        confidence=kcfg.default_confidence,
    )
