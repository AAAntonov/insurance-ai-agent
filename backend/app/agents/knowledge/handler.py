from typing import Any

from app.agents.base import BaseAgent


class KnowledgeAgent(BaseAgent):
    name = "knowledge"
    config_path = "config/agents/knowledge.yaml"
    prompt_path = "prompts/knowledge.md"

    async def run(self, state: dict[str, Any]) -> dict[str, Any]:
        return state
