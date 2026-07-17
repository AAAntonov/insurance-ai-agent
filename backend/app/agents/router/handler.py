from typing import Any

from app.agents.router.service import RouterAgentService
from app.agents.router.schemas import RouterRunRequest, RouterRunResponse


class RouterAgent:
    name = "router"

    def __init__(self, provider=None) -> None:
        self._service = RouterAgentService(provider=provider)

    async def run(self, user_id: str, request: RouterRunRequest) -> RouterRunResponse:
        return await self.run_with_error_logging(user_id, request)

    async def run_with_error_logging(
        self, user_id: str, request: RouterRunRequest
    ) -> RouterRunResponse:
        return await self._service.run_with_error_logging(user_id, request)
