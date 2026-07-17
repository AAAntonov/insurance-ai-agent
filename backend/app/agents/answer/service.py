import hashlib
import uuid
from datetime import UTC, datetime

from app.agents.answer.context_builder import build_sources_context
from app.agents.answer.exceptions import (
    AnswerAgentDisabledError,
    AnswerAgentError,
    AnswerContextLimitError,
    AnswerEmptyQuestionError,
    AnswerInvalidRouteError,
    AnswerMissingPromptError,
    AnswerMissingRetrievalError,
    AnswerProviderUnavailableError,
    AnswerTimeoutError,
    AnswerUnknownInsuranceTypeError,
    AnswerUnknownModelError,
)
from app.agents.answer.mock_provider import MockAnswerProvider
from app.agents.answer.openai_provider import OpenAIAnswerProvider
from app.agents.answer.postprocess import build_insufficient_evidence_output, postprocess_answer_output
from app.agents.answer.provider_base import AnswerLLMProvider
from app.agents.answer.schemas import (
    AnswerAgentInput,
    AnswerConfigResponse,
    AnswerRunRequest,
    AnswerRunResponse,
)
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.services.answer_run_logger import log_answer_run


class AnswerAgentService:
    AGENT_ID = "answer"
    ALLOWED_ROUTES = {"retrieval"}

    def __init__(self, provider: AnswerLLMProvider | None = None) -> None:
        self._provider_override = provider

    def _is_mock_mode(self) -> bool:
        return EnvSettings().answer_mock_mode

    def _get_provider(self) -> AnswerLLMProvider:
        if self._provider_override is not None:
            return self._provider_override
        if self._is_mock_mode():
            return MockAnswerProvider()
        return OpenAIAnswerProvider()

    def _load_agent_config(self):
        config = get_config()
        agent_cfg = config.agents.agents.get(self.AGENT_ID)
        if agent_cfg is None:
            raise AnswerAgentError("Конфигурация Answer Agent не найдена")
        if not agent_cfg.enabled:
            raise AnswerAgentDisabledError("Answer Agent отключён")
        if agent_cfg.model not in config.models.models:
            raise AnswerUnknownModelError(f"Неизвестная модель: {agent_cfg.model}")
        return config, agent_cfg

    def _load_prompt(self, prompt_path: str) -> tuple[str, str]:
        path = get_project_root() / prompt_path
        if not path.exists():
            raise AnswerMissingPromptError(f"Файл промпта не найден: {prompt_path}")
        content = path.read_text(encoding="utf-8")
        version = hashlib.sha256(content.encode()).hexdigest()[:12]
        return content, version

    def _validate_insurance_type(self, insurance_type: str) -> None:
        config = get_config()
        if insurance_type not in config.get_insurance_type_ids():
            raise AnswerUnknownInsuranceTypeError(
                f"Неизвестный insurance_type: {insurance_type}"
            )

    def _build_input(self, user_id: str, request: AnswerRunRequest) -> AnswerAgentInput:
        question = request.question.strip()
        if not question:
            raise AnswerEmptyQuestionError("Вопрос не может быть пустым")
        if request.retrieval_result is None:
            raise AnswerMissingRetrievalError("retrieval_result обязателен")
        if request.route not in self.ALLOWED_ROUTES:
            raise AnswerInvalidRouteError(
                "Answer Agent доступен только при route=retrieval"
            )

        self._validate_insurance_type(request.insurance_type)

        config = get_config()
        ctx_limit = config.storage.answer.max_conversation_context_chars
        if len(request.conversation_context) > ctx_limit * 2:
            raise AnswerContextLimitError("Превышен лимит conversation_context")

        return AnswerAgentInput(
            question_id=request.question_id,
            user_id=user_id,
            question=question,
            insurance_type=request.insurance_type,
            topic=request.topic,
            conversation_context=request.conversation_context[:ctx_limit],
            retrieval_result=request.retrieval_result,
            response_language=request.response_language,
            response_style=request.response_style,
        )

    async def run(self, user_id: str, request: AnswerRunRequest) -> AnswerRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        config, agent_cfg = self._load_agent_config()
        prompt_content, prompt_version = self._load_prompt(agent_cfg.prompt)
        model_id = agent_cfg.model
        defaults = config.models.defaults
        mock_mode = self._is_mock_mode() or self._provider_override is not None

        agent_input = self._build_input(user_id, request)
        input_source_ids = [s.source_id for s in agent_input.retrieval_result.sources]

        if not agent_input.retrieval_result.sources:
            output = build_insufficient_evidence_output(agent_input)
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            response = AnswerRunResponse(
                result=output,
                run_id=run_id,
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                mock_mode=mock_mode,
                timestamp=finished.isoformat(),
            )
            log_answer_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                insurance_type=request.insurance_type,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                input_source_ids=input_source_ids,
                used_source_ids=[],
                status=output.status.value,
                unsupported_claims_count=0,
                needs_methodologist=output.needs_methodologist,
                error_type=None,
                mock_mode=mock_mode,
            )
            return response

        if not agent_input.retrieval_result.sufficient_evidence:
            output = build_insufficient_evidence_output(agent_input)
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            response = AnswerRunResponse(
                result=output,
                run_id=run_id,
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                mock_mode=mock_mode,
                timestamp=finished.isoformat(),
            )
            log_answer_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                insurance_type=request.insurance_type,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                input_source_ids=input_source_ids,
                used_source_ids=[],
                status=output.status.value,
                unsupported_claims_count=0,
                needs_methodologist=output.needs_methodologist,
                error_type=None,
                mock_mode=mock_mode,
            )
            return response

        sources_context, used_sources = build_sources_context(
            agent_input.retrieval_result.sources
        )
        provider = self._get_provider()
        max_retries = defaults.max_retries
        last_error: AnswerAgentError | None = None
        llm_output = None

        for attempt in range(max_retries + 1):
            try:
                llm_output = await provider.generate(
                    agent_input,
                    sources_context,
                    prompt_content,
                    model_id=model_id,
                    temperature=defaults.temperature,
                    timeout_seconds=defaults.timeout_seconds,
                )
                break
            except (AnswerTimeoutError, AnswerProviderUnavailableError) as exc:
                last_error = exc
                if attempt >= max_retries:
                    raise
            except AnswerAgentError:
                raise

        if llm_output is None:
            assert last_error is not None
            raise last_error

        output = postprocess_answer_output(llm_output, agent_input, used_sources=used_sources)
        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)

        response = AnswerRunResponse(
            result=output,
            run_id=run_id,
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            timestamp=finished.isoformat(),
        )

        log_answer_run(
            run_id=run_id,
            user_id=user_id,
            question_id=request.question_id,
            insurance_type=request.insurance_type,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            input_source_ids=input_source_ids,
            used_source_ids=output.used_source_ids,
            status=output.status.value,
            unsupported_claims_count=len(output.unsupported_claims),
            needs_methodologist=output.needs_methodologist,
            error_type=None,
            mock_mode=mock_mode,
        )
        return response

    async def run_with_error_logging(
        self, user_id: str, request: AnswerRunRequest
    ) -> AnswerRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        try:
            return await self.run(user_id, request)
        except AnswerAgentError as exc:
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            mock_mode = self._is_mock_mode() or self._provider_override is not None
            try:
                _, agent_cfg = self._load_agent_config()
                model_id = agent_cfg.model
                _, prompt_version = self._load_prompt(agent_cfg.prompt)
            except AnswerAgentError:
                model_id = "unknown"
                prompt_version = "unknown"

            input_source_ids = (
                [s.source_id for s in request.retrieval_result.sources]
                if request.retrieval_result
                else []
            )
            log_answer_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                insurance_type=request.insurance_type,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                input_source_ids=input_source_ids,
                used_source_ids=[],
                status="failed",
                unsupported_claims_count=0,
                needs_methodologist=False,
                error_type=exc.error_type,
                mock_mode=mock_mode,
            )
            raise

    def get_config_summary(self) -> AnswerConfigResponse:
        config, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        defaults = config.models.defaults
        answer_cfg = config.storage.answer
        return AnswerConfigResponse(
            enabled=agent_cfg.enabled,
            model_id=agent_cfg.model,
            prompt_file=agent_cfg.prompt,
            prompt_version=prompt_version,
            temperature=defaults.temperature,
            timeout_seconds=defaults.timeout_seconds,
            max_retries=defaults.max_retries,
            mock_mode=self._is_mock_mode(),
            max_sources=answer_cfg.max_sources,
            max_conversation_context_chars=answer_cfg.max_conversation_context_chars,
            max_quoted_fragment_length=answer_cfg.max_quoted_fragment_length,
        )


def get_answer_service() -> AnswerAgentService:
    return AnswerAgentService()
