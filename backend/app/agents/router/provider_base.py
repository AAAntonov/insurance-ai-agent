from abc import ABC, abstractmethod

from app.agents.router.schemas import RouterAgentInput, RouterLLMOutput


class RouterLLMProvider(ABC):
    @abstractmethod
    async def route(
        self,
        agent_input: RouterAgentInput,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> RouterLLMOutput:
        ...
