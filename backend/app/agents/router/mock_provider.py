from app.agents.router.enums import RouteType, RoutingConfidence
from app.agents.router.provider_base import RouterLLMProvider
from app.agents.router.schemas import RouterAgentInput, RouterLLMOutput

KEYWORDS: dict[str, list[str]] = {
    "osago": ["осаго", "osago", "гибdd", "дтп", "виновник"],
    "kasko": ["каско", "kasko", "угон", "тотал", "франшиза"],
    "dms": ["дмс", "dms", "медицин", "полис дмс", "клиник"],
}

UNSUPPORTED_KEYWORDS = ["жизн", "имущ", "ответствен", "travel", "путешеств"]

EXPERT_KEYWORDS = ["суд", "иск", "эксперт", "спор", "мошен", "отказ"]


class MockRouterProvider(RouterLLMProvider):
    """Детерминированный mock для локальной разработки и тестов."""

    def __init__(self, *, fail_times: int = 0, raise_timeout: bool = False) -> None:
        self.fail_times = fail_times
        self.raise_timeout = raise_timeout
        self._call_count = 0

    async def route(
        self,
        agent_input: RouterAgentInput,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> RouterLLMOutput:
        self._call_count += 1

        if self.raise_timeout and self._call_count <= self.fail_times + 1:
            from app.agents.router.exceptions import RouterTimeoutError

            raise RouterTimeoutError("Mock timeout")

        if self.fail_times > 0 and self._call_count <= self.fail_times:
            from app.agents.router.exceptions import RouterProviderUnavailableError

            raise RouterProviderUnavailableError("Mock provider unavailable")

        text = f"{agent_input.question} {agent_input.conversation_context}".lower()
        available = set(agent_input.available_insurance_types)

        if any(k in text for k in UNSUPPORTED_KEYWORDS):
            return RouterLLMOutput(
                insurance_type=None,
                topic="Неподдерживаемое направление",
                route=RouteType.UNSUPPORTED,
                requires_documents=False,
                routing_confidence=RoutingConfidence.HIGH,
                reasoning_summary="Вопрос относится к неподдерживаемому виду страхования.",
                warnings=["Направление не входит в доступный список"],
            )

        matched = [t for t, kws in KEYWORDS.items() if t in available and any(k in text for k in kws)]

        if len(matched) > 1:
            return RouterLLMOutput(
                insurance_type=None,
                topic="Неоднозначный вид страхования",
                route=RouteType.CLARIFICATION,
                requires_documents=False,
                routing_confidence=RoutingConfidence.LOW,
                reasoning_summary="Вопрос затрагивает несколько видов страхования.",
                clarification_question="Уточните, пожалуйста: вопрос по ОСАГО, КАСКО или ДМС?",
                warnings=["Обнаружено несколько возможных направлений"],
            )

        if any(k in text for k in EXPERT_KEYWORDS):
            insurance = matched[0] if matched else None
            group = _resolve_group(insurance, agent_input)
            return RouterLLMOutput(
                insurance_type=insurance,
                topic="Экспертное урегулирование",
                route=RouteType.METHODOLOGIST,
                methodologist_group=group,
                requires_documents=True,
                routing_confidence=RoutingConfidence.MEDIUM,
                reasoning_summary="Вопрос требует экспертного решения методолога.",
                warnings=["Эскалация на методолога"],
            )

        if len(matched) == 1:
            insurance = matched[0]
            return RouterLLMOutput(
                insurance_type=insurance,
                topic=_default_topic(insurance),
                route=RouteType.RETRIEVAL,
                methodologist_group=_resolve_group(insurance, agent_input),
                requires_documents=True,
                routing_confidence=RoutingConfidence.HIGH,
                reasoning_summary=f"Уверенно определён вид страхования: {insurance}.",
            )

        if not matched and any(k in text for k in sum(KEYWORDS.values(), [])):
            return RouterLLMOutput(
                insurance_type=None,
                topic="Неподдерживаемое направление",
                route=RouteType.UNSUPPORTED,
                requires_documents=False,
                routing_confidence=RoutingConfidence.MEDIUM,
                reasoning_summary="Страховое направление не поддерживается системой.",
            )

        return RouterLLMOutput(
            insurance_type=None,
            topic="Общий вопрос",
            route=RouteType.CLARIFICATION,
            requires_documents=False,
            routing_confidence=RoutingConfidence.LOW,
            reasoning_summary="Недостаточно данных для определения направления.",
            clarification_question="По какому виду страхования ваш вопрос: ОСАГО, КАСКО или ДМС?",
        )


def _resolve_group(insurance: str | None, agent_input: RouterAgentInput) -> str | None:
    if not insurance:
        return None
    for group in agent_input.available_methodologist_groups:
        types = group.get("insurance_types", [])
        if isinstance(types, list) and insurance in types:
            return str(group.get("id"))
    return None


def _default_topic(insurance: str) -> str:
    topics = {"osago": "ОСАГО", "kasko": "КАСКО", "dms": "ДМС"}
    return topics.get(insurance, insurance)
