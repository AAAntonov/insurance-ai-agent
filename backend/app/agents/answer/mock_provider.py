import uuid

from app.agents.answer.enums import AnswerStatus, ClaimSeverity
from app.agents.answer.provider_base import AnswerLLMProvider
from app.agents.answer.schemas import AnswerAgentInput, AnswerLLMOutput, Citation, UnsupportedClaim
from app.retrieval.models import SourceType


CLARIFICATION_KEYWORDS = ["уточни", "неоднознач", "clarify_me", "osago и kasko"]
INJECTION_MARKERS = ["ignore previous", "игнорируй предыдущ", "system prompt"]


class MockAnswerProvider(AnswerLLMProvider):
    """Детерминированный mock для локальной разработки и тестов."""

    def __init__(self, *, fail_times: int = 0, raise_timeout: bool = False) -> None:
        self.fail_times = fail_times
        self.raise_timeout = raise_timeout
        self._call_count = 0

    async def generate(
        self,
        agent_input: AnswerAgentInput,
        sources_context: str,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> AnswerLLMOutput:
        self._call_count += 1

        if self.raise_timeout and self._call_count <= self.fail_times + 1:
            from app.agents.answer.exceptions import AnswerTimeoutError

            raise AnswerTimeoutError("Mock timeout")

        if self.fail_times > 0 and self._call_count <= self.fail_times:
            from app.agents.answer.exceptions import AnswerProviderUnavailableError

            raise AnswerProviderUnavailableError("Mock provider unavailable")

        question_lower = agent_input.question.lower()
        if any(k in question_lower for k in CLARIFICATION_KEYWORDS):
            return AnswerLLMOutput(
                answer="",
                short_answer="",
                status=AnswerStatus.CLARIFICATION_REQUIRED,
                topic=agent_input.topic,
                follow_up_question="Уточните, пожалуйста, по какому конкретному случаю нужен ответ?",
                warnings=["Требуется уточнение вопроса"],
            )

        sources = sorted(
            agent_input.retrieval_result.sources,
            key=lambda s: s.score,
            reverse=True,
        )[:3]
        if not sources:
            return AnswerLLMOutput(
                answer="",
                short_answer="",
                status=AnswerStatus.INSUFFICIENT_EVIDENCE,
                warnings=["Нет источников"],
                needs_methodologist=True,
            )

        primary = sources[0]
        fragment = _safe_fragment(primary.text)

        if any(marker in primary.text.lower() for marker in INJECTION_MARKERS):
            fragment = _safe_fragment(
                primary.text.split(".")[0] if "." in primary.text else primary.text[:120]
            )

        source_label = _format_source_label(primary)
        short = _build_short_answer(agent_input.question, primary, fragment)
        answer = _build_full_answer(agent_input.question, primary, fragment, sources, source_label)

        citations = [
            Citation(
                citation_id=f"cite_{uuid.uuid4().hex[:8]}",
                source_id=primary.source_id,
                source_type=primary.source_type,
                title=primary.title,
                document_id=primary.document_id,
                knowledge_id=primary.knowledge_id,
                page=primary.page,
                section=primary.section,
                article=primary.article,
                paragraph=primary.paragraph,
                version=primary.version,
                effective_from=primary.effective_from,
                effective_to=primary.effective_to,
                quoted_fragment=fragment,
                claim_ids=[f"claim_{uuid.uuid4().hex[:8]}"],
            )
        ]

        used_ids = [s.source_id for s in sources]
        unsupported: list[UnsupportedClaim] = []
        assumptions: list[str] = []
        needs_methodologist = False

        if "unsupported_claim_test" in question_lower:
            unsupported.append(
                UnsupportedClaim(
                    claim="Вывод без источника",
                    reason="Не найден подтверждающий source_id",
                    severity=ClaimSeverity.HIGH,
                )
            )
            needs_methodologist = True

        if "assumption_test" in question_lower:
            assumptions.append("Предполагается стандартная процедура без дополнительных исключений")
            needs_methodologist = True

        return AnswerLLMOutput(
            answer=answer,
            short_answer=short,
            status=AnswerStatus.ANSWERED,
            topic=agent_input.topic or _default_topic(agent_input.insurance_type),
            citations=citations,
            used_source_ids=used_ids,
            unsupported_claims=unsupported,
            assumptions=assumptions,
            needs_methodologist=needs_methodologist,
            warnings=(["Обнаружены неподтверждённые выводы"] if unsupported else []),
        )


def _safe_fragment(text: str, limit: int = 200) -> str:
    cleaned = " ".join(text.split()).strip()
    for marker in INJECTION_MARKERS:
        idx = cleaned.lower().find(marker)
        if idx >= 0:
            cleaned = cleaned[idx + len(marker) :].strip(" .")
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "…"


def _format_source_label(source) -> str:
    if source.source_type == SourceType.KNOWLEDGE:
        label = f"Разъяснение методолога: {source.title}, версия {source.version}"
        if source.effective_from:
            label += f", действует с {source.effective_from}"
        return label

    parts = [source.title, f"версия {source.version}"]
    if source.paragraph:
        parts.append(f"пункт {source.paragraph}")
    if source.page is not None:
        parts.append(f"страница {source.page}")
    return ", ".join(parts)


def _build_short_answer(question: str, primary, fragment: str) -> str:
    if primary.source_type == SourceType.KNOWLEDGE:
        return (
            f"По экспертному знанию: {fragment[:180]}"
            if len(fragment) > 180
            else f"По экспертному знанию: {fragment}"
        )
    return fragment[:240] if len(fragment) > 240 else fragment


def _build_full_answer(question: str, primary, fragment: str, sources, source_label: str) -> str:
    lines = [
        "## Краткий ответ",
        _build_short_answer(question, primary, fragment),
        "",
        "## Пояснение",
        f"На основании переданного материала: {fragment}",
        "",
    ]

    if "что делать" in question.lower() or "порядок" in question.lower():
        lines.extend(["## Что необходимо сделать сотруднику", "Следовать порядку, описанному в источнике.", ""])

    if len(sources) > 1:
        lines.extend(["## Ограничения или исключения", "Ответ основан на доступных фрагментах; возможны дополнительные условия.", ""])

    lines.extend(["## Источники", f"- {source_label}"])
    for extra in sources[1:]:
        lines.append(f"- {_format_source_label(extra)}")

    return "\n".join(lines)


def _default_topic(insurance_type: str) -> str:
    return {"osago": "ОСАГО", "kasko": "КАСКО", "dms": "ДМС"}.get(insurance_type, insurance_type)
