from abc import ABC, abstractmethod

from app.agents.answer.schemas import AnswerAgentInput, AnswerLLMOutput


class AnswerLLMProvider(ABC):
    @abstractmethod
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
        pass
