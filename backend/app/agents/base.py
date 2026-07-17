from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    """Базовый класс для всех агентов. Каждый агент независим."""

    name: str
    config_path: str
    prompt_path: str

    @abstractmethod
    async def run(self, state: dict[str, Any]) -> dict[str, Any]:
        """Выполнить агент с текущим состоянием графа."""
        ...
