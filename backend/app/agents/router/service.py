import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

from app.agents.router.exceptions import (
    RouterAgentDisabledError,
    RouterAgentError,
    RouterEmptyQuestionError,
    RouterMissingPromptError,
    RouterProviderUnavailableError,
    RouterTimeoutError,
    RouterUnknownModelError,
)
from app.agents.router.mock_provider import MockRouterProvider
from app.agents.router.openai_provider import OpenAIRouterProvider
from app.agents.router.postprocess import postprocess_router_output
from app.agents.router.provider_base import RouterLLMProvider
from app.agents.router.schemas import (
    RouterAgentInput,
    RouterAgentOutput,
    RouterConfigResponse,
    RouterRunRequest,
    RouterRunResponse,
)
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.services.agent_run_logger import log_agent_run
from app.services.question_service import save_routing_to_question


class RouterAgentService:
    AGENT_ID = "router"

    def __init__(self, provider: RouterLLMProvider | None = None) -> None:
        self._provider_override = provider

    def _is_mock_mode(self) -> bool:
        env = EnvSettings()
        return env.router_mock_mode

    def _get_provider(self) -> RouterLLMProvider:
        if self._provider_override is not None:
            return self._provider_override
        if self._is_mock_mode():
            return MockRouterProvider()
        return OpenAIRouterProvider()

    def _load_agent_config(self):
        config = get_config()
        agent_cfg = config.agents.agents.get(self.AGENT_ID)
        if agent_cfg is None:
            raise RouterAgentError("Конфигурация Router Agent не найдена")
        if not agent_cfg.enabled:
            raise RouterAgentDisabledError("Router Agent отключён")
        if agent_cfg.model not in config.models.models:
            raise RouterUnknownModelError(f"Неизвестная модель: {agent_cfg.model}")
        return config, agent_cfg

    def _load_prompt(self, prompt_path: str) -> tuple[str, str]:
        path = get_project_root() / prompt_path
        if not path.exists():
            raise RouterMissingPromptError(f"Файл промпта не найден: {prompt_path}")
        content = path.read_text(encoding="utf-8")
        version = hashlib.sha256(content.encode()).hexdigest()[:12]
        return content, version

    def _build_input(self, user_id: str, request: RouterRunRequest) -> RouterAgentInput:
        question = request.question.strip()
        if not question:
            raise RouterEmptyQuestionError("Вопрос не может быть пустым")

        config = get_config()
        insurance_types = [
            {"id": t.id, "name": t.name}
            for t in config.insurance_types.insurance_types
        ]
        groups = [
            {
                "id": g.id,
                "name": g.name,
                "insurance_types": g.insurance_types,
            }
            for g in config.methodologist_groups.groups
        ]

        return RouterAgentInput(
            question_id=request.question_id,
            user_id=user_id,
            question=question,
            conversation_context=request.conversation_context.strip(),
            available_insurance_types=[t["id"] for t in insurance_types],
            available_methodologist_groups=groups,
        )

    async def run(self, user_id: str, request: RouterRunRequest) -> RouterRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        config, agent_cfg = self._load_agent_config()
        prompt_content, prompt_version = self._load_prompt(agent_cfg.prompt)
        model_id = agent_cfg.model
        defaults = config.models.defaults
        mock_mode = self._is_mock_mode() or self._provider_override is not None

        agent_input = self._build_input(user_id, request)
        provider = self._get_provider()
        max_retries = defaults.max_retries

        last_error: RouterAgentError | None = None
        llm_output = None

        for attempt in range(max_retries + 1):
            try:
                llm_output = await provider.route(
                    agent_input,
                    prompt_content,
                    model_id=model_id,
                    temperature=defaults.temperature,
                    timeout_seconds=defaults.timeout_seconds,
                )
                break
            except (RouterTimeoutError, RouterProviderUnavailableError) as exc:
                last_error = exc
                if attempt >= max_retries:
                    raise
            except RouterAgentError:
                raise

        if llm_output is None:
            assert last_error is not None
            raise last_error

        output = postprocess_router_output(llm_output, agent_input)
        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)

        if request.question_id:
            save_routing_to_question(request.question_id, output, user_id=user_id)

        response = RouterRunResponse(
            result=output,
            run_id=run_id,
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            timestamp=finished.isoformat(),
        )

        log_agent_run(
            run_id=run_id,
            agent_id=self.AGENT_ID,
            user_id=user_id,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            input_summary={
                "question_preview": agent_input.question[:200],
                "has_context": bool(agent_input.conversation_context),
                "question_id": request.question_id,
            },
            output=output.model_dump(mode="json"),
            model_id=model_id,
            prompt_version=prompt_version,
            status="success",
            error_type=None,
            mock_mode=mock_mode,
        )

        return response

    async def run_with_error_logging(
        self, user_id: str, request: RouterRunRequest
    ) -> RouterRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        try:
            return await self.run(user_id, request)
        except RouterAgentError as exc:
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            mock_mode = self._is_mock_mode() or self._provider_override is not None
            try:
                _, agent_cfg = self._load_agent_config()
                model_id = agent_cfg.model
                _, prompt_version = self._load_prompt(agent_cfg.prompt)
            except RouterAgentError:
                model_id = "unknown"
                prompt_version = "unknown"

            log_agent_run(
                run_id=run_id,
                agent_id=self.AGENT_ID,
                user_id=user_id,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                input_summary={
                    "question_preview": request.question[:200],
                    "has_context": bool(request.conversation_context),
                    "question_id": request.question_id,
                },
                output=None,
                model_id=model_id,
                prompt_version=prompt_version,
                status="error",
                error_type=exc.error_type,
                mock_mode=mock_mode,
            )
            raise

    def get_config_summary(self) -> RouterConfigResponse:
        config, agent_cfg = self._load_agent_config()
        prompt_path = agent_cfg.prompt
        _, prompt_version = self._load_prompt(prompt_path)
        defaults = config.models.defaults

        return RouterConfigResponse(
            enabled=agent_cfg.enabled,
            model_id=agent_cfg.model,
            prompt_file=prompt_path,
            prompt_version=prompt_version,
            temperature=defaults.temperature,
            timeout_seconds=defaults.timeout_seconds,
            max_retries=defaults.max_retries,
            mock_mode=self._is_mock_mode(),
            available_insurance_types=[
                {"id": t.id, "name": t.name}
                for t in config.insurance_types.insurance_types
            ],
            available_methodologist_groups=[
                {
                    "id": g.id,
                    "name": g.name,
                    "insurance_types": g.insurance_types,
                }
                for g in config.methodologist_groups.groups
            ],
        )


def get_router_service() -> RouterAgentService:
    return RouterAgentService()
