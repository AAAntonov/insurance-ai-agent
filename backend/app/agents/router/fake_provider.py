from typing import Any

from app.agents.router.provider_base import RouterLLMProvider
from app.agents.router.schemas import RouterAgentInput, RouterLLMOutput


class FakeRouterProvider(RouterLLMProvider):
    """Тестовый провайдер с заданным ответом или ошибкой."""

    def __init__(
        self,
        response: RouterLLMOutput | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.call_count = 0

    async def route(
        self,
        agent_input: RouterAgentInput,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> RouterLLMOutput:
        self.call_count += 1
        if self.error:
            raise self.error
        assert self.response is not None
        return self.response
