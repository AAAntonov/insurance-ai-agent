import hashlib
import uuid
from datetime import UTC, datetime

from app.agents.quality.exceptions import (
    QualityAgentDisabledError,
    QualityAgentError,
    QualityMissingInputError,
    QualityMissingPromptError,
    QualityUnknownModelError,
)
from app.agents.quality.rules import evaluate_quality
from app.agents.quality.schemas import (
    QualityAgentInput,
    QualityConfigResponse,
    QualityRunRequest,
    QualityRunResponse,
)
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.services.quality_run_logger import log_quality_run


class QualityAgentService:
    AGENT_ID = "quality"

    def _is_mock_mode(self) -> bool:
        return EnvSettings().quality_mock_mode

    def _load_agent_config(self):
        config = get_config()
        agent_cfg = config.agents.agents.get(self.AGENT_ID)
        if agent_cfg is None:
            raise QualityAgentError("Конфигурация Quality Agent не найдена")
        if not agent_cfg.enabled:
            raise QualityAgentDisabledError("Quality Agent отключён")
        if agent_cfg.model not in config.models.models:
            raise QualityUnknownModelError(f"Неизвестная модель: {agent_cfg.model}")
        return config, agent_cfg

    def _load_prompt(self, prompt_path: str) -> tuple[str, str]:
        path = get_project_root() / prompt_path
        if not path.exists():
            raise QualityMissingPromptError(f"Файл промпта не найден: {prompt_path}")
        content = path.read_text(encoding="utf-8")
        version = hashlib.sha256(content.encode()).hexdigest()[:12]
        return content, version

    def _build_input(self, user_id: str, request: QualityRunRequest) -> QualityAgentInput:
        if not request.question.strip():
            raise QualityMissingInputError("question обязателен")
        for name, val in [
            ("router_result", request.router_result),
            ("retrieval_result", request.retrieval_result),
            ("answer_result", request.answer_result),
            ("citation_result", request.citation_result),
        ]:
            if val is None:
                raise QualityMissingInputError(f"{name} обязателен")

        return QualityAgentInput(
            question_id=request.question_id,
            user_id=user_id,
            question=request.question.strip(),
            router_result=request.router_result,
            retrieval_result=request.retrieval_result,
            answer_result=request.answer_result,
            citation_result=request.citation_result,
            attempt_counters=request.attempt_counters,
            max_attempts=request.max_attempts,
            context_metadata=request.context_metadata,
        )

    def run(self, user_id: str, request: QualityRunRequest) -> QualityRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        _, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        model_id = agent_cfg.model
        mock_mode = self._is_mock_mode()

        agent_input = self._build_input(user_id, request)
        output = evaluate_quality(agent_input)

        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)

        failed_checks = [
            k for k, v in output.scorecard.model_dump().items()
            if v["status"] == "fail"
        ]
        warning_checks = [
            k for k, v in output.scorecard.model_dump().items()
            if v["status"] == "warning"
        ]

        log_quality_run(
            run_id=run_id,
            user_id=user_id,
            question_id=request.question_id,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            decision=output.decision.value,
            quality_status=output.quality_status.value,
            retry_target=output.retry_target,
            needs_methodologist=output.needs_methodologist,
            methodologist_group=output.methodologist_group,
            failed_checks=failed_checks,
            warning_checks=warning_checks,
            attempt_counters=agent_input.attempt_counters.model_dump(),
            model_id=model_id,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            error_type=None,
        )

        return QualityRunResponse(
            result=output,
            run_id=run_id,
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            timestamp=finished.isoformat(),
        )

    def run_with_error_logging(self, user_id: str, request: QualityRunRequest) -> QualityRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        try:
            return self.run(user_id, request)
        except QualityAgentError as exc:
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            mock_mode = self._is_mock_mode()
            try:
                _, agent_cfg = self._load_agent_config()
                model_id = agent_cfg.model
                _, prompt_version = self._load_prompt(agent_cfg.prompt)
            except QualityAgentError:
                model_id = "unknown"
                prompt_version = "unknown"
            log_quality_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                decision="fail",
                quality_status="failed",
                retry_target=None,
                needs_methodologist=False,
                methodologist_group=None,
                failed_checks=[],
                warning_checks=[],
                attempt_counters=request.attempt_counters.model_dump(),
                model_id=model_id,
                prompt_version=prompt_version,
                mock_mode=mock_mode,
                error_type=exc.error_type,
            )
            raise

    def get_config_summary(self) -> QualityConfigResponse:
        _, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        qcfg = get_config().quality.quality
        return QualityConfigResponse(
            enabled=agent_cfg.enabled,
            model_id=agent_cfg.model,
            prompt_file=agent_cfg.prompt,
            prompt_version=prompt_version,
            mock_mode=self._is_mock_mode(),
            max_retrieval_attempts=qcfg.max_retrieval_attempts,
            max_answer_attempts=qcfg.max_answer_attempts,
            max_citation_attempts=qcfg.max_citation_attempts,
            allow_partial_citations=qcfg.allow_partial_citations,
            fallback_methodologist_group=qcfg.fallback_methodologist_group,
        )


def get_quality_service() -> QualityAgentService:
    return QualityAgentService()
