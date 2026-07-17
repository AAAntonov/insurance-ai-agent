from app.agents.answer.provider_base import AnswerLLMProvider
from app.agents.answer.schemas import AnswerAgentInput, AnswerLLMOutput


class FakeAnswerProvider(AnswerLLMProvider):
    """Тестовый провайдер с заданным ответом или ошибкой."""

    def __init__(
        self,
        response: AnswerLLMOutput | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.call_count = 0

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
        self.call_count += 1
        if self.error:
            raise self.error
        assert self.response is not None
        return self.response
