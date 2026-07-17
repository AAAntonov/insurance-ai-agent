import hashlib
import uuid
from datetime import UTC, datetime

from app.agents.answer.enums import AnswerStatus
from app.agents.citation.enums import CitationValidationStatus
from app.agents.citation.exceptions import (
    CitationAgentDisabledError,
    CitationAgentError,
    CitationMissingAnswerError,
    CitationMissingPromptError,
    CitationMissingRetrievalError,
    CitationUnknownInsuranceTypeError,
    CitationUnknownModelError,
)
from app.agents.citation.schemas import (
    CitationAgentInput,
    CitationAgentOutput,
    CitationConfigResponse,
    CitationRunRequest,
    CitationRunResponse,
)
from app.agents.citation.validator import validate_citations
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.services.citation_run_logger import log_citation_run


class CitationAgentService:
    AGENT_ID = "citation"

    def _is_mock_mode(self) -> bool:
        return EnvSettings().citation_mock_mode

    def _load_agent_config(self):
        config = get_config()
        agent_cfg = config.agents.agents.get(self.AGENT_ID)
        if agent_cfg is None:
            raise CitationAgentError("Конфигурация Citation Agent не найдена")
        if not agent_cfg.enabled:
            raise CitationAgentDisabledError("Citation Agent отключён")
        if agent_cfg.model not in config.models.models:
            raise CitationUnknownModelError(f"Неизвестная модель: {agent_cfg.model}")
        return config, agent_cfg

    def _load_prompt(self, prompt_path: str) -> tuple[str, str]:
        path = get_project_root() / prompt_path
        if not path.exists():
            raise CitationMissingPromptError(f"Файл промпта не найден: {prompt_path}")
        content = path.read_text(encoding="utf-8")
        version = hashlib.sha256(content.encode()).hexdigest()[:12]
        return content, version

    def _validate_insurance_type(self, insurance_type: str) -> None:
        config = get_config()
        if insurance_type not in config.get_insurance_type_ids():
            raise CitationUnknownInsuranceTypeError(
                f"Неизвестный insurance_type: {insurance_type}"
            )

    def _build_input(self, user_id: str, request: CitationRunRequest) -> CitationAgentInput:
        if request.answer_result is None:
            raise CitationMissingAnswerError("answer_result обязателен")
        if request.retrieval_result is None:
            raise CitationMissingRetrievalError("retrieval_result обязателен")
        self._validate_insurance_type(request.insurance_type)
        return CitationAgentInput(
            question_id=request.question_id,
            user_id=user_id,
            question=request.question.strip(),
            insurance_type=request.insurance_type,
            answer_result=request.answer_result,
            retrieval_result=request.retrieval_result,
        )

    def run(self, user_id: str, request: CitationRunRequest) -> CitationRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        _, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        model_id = agent_cfg.model
        mock_mode = self._is_mock_mode()

        agent_input = self._build_input(user_id, request)
        answer = agent_input.answer_result

        if answer.status in (AnswerStatus.INSUFFICIENT_EVIDENCE, AnswerStatus.CLARIFICATION_REQUIRED):
            output = CitationAgentOutput(
                validation_status=CitationValidationStatus.INVALID,
                insurance_type=agent_input.insurance_type,
                needs_methodologist=True,
                warnings=[f"Answer status={answer.status.value}, проверка citations пропущена"],
                summary="Citation validation skipped for non-answered status",
            )
        elif not answer.citations:
            output = CitationAgentOutput(
                validation_status=CitationValidationStatus.INVALID,
                insurance_type=agent_input.insurance_type,
                needs_methodologist=True,
                warnings=["Citations отсутствуют в answer_result"],
                summary="No citations to validate",
            )
        else:
            output = validate_citations(
                citations=answer.citations,
                sources=agent_input.retrieval_result.sources,
                insurance_type=agent_input.insurance_type,
                unsupported_claims_count=len(answer.unsupported_claims),
                answer_needs_methodologist=answer.needs_methodologist,
            )

        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)
        response = CitationRunResponse(
            result=output,
            run_id=run_id,
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            timestamp=finished.isoformat(),
        )

        log_citation_run(
            run_id=run_id,
            user_id=user_id,
            question_id=request.question_id,
            insurance_type=request.insurance_type,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            model_id=model_id,
            prompt_version=prompt_version,
            validation_status=output.validation_status.value,
            verified_count=output.verified_citations_count,
            partial_count=output.partial_citations_count,
            invalid_count=output.invalid_citations_count,
            needs_methodologist=output.needs_methodologist,
            error_type=None,
            mock_mode=mock_mode,
        )
        return response

    def run_with_error_logging(self, user_id: str, request: CitationRunRequest) -> CitationRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        try:
            return self.run(user_id, request)
        except CitationAgentError as exc:
            finished = datetime.now(UTC)
            duration_ms = int((finished - started).total_seconds() * 1000)
            mock_mode = self._is_mock_mode()
            try:
                _, agent_cfg = self._load_agent_config()
                model_id = agent_cfg.model
                _, prompt_version = self._load_prompt(agent_cfg.prompt)
            except CitationAgentError:
                model_id = "unknown"
                prompt_version = "unknown"
            log_citation_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                insurance_type=request.insurance_type,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=duration_ms,
                model_id=model_id,
                prompt_version=prompt_version,
                validation_status="failed",
                verified_count=0,
                partial_count=0,
                invalid_count=0,
                needs_methodologist=False,
                error_type=exc.error_type,
                mock_mode=mock_mode,
            )
            raise

    def get_config_summary(self) -> CitationConfigResponse:
        _, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        cfg = get_config().storage.citation
        return CitationConfigResponse(
            enabled=agent_cfg.enabled,
            model_id=agent_cfg.model,
            prompt_file=agent_cfg.prompt,
            prompt_version=prompt_version,
            mock_mode=self._is_mock_mode(),
            require_fragment_match=cfg.require_fragment_match,
            require_metadata_match=cfg.require_metadata_match,
            min_valid_citations_for_valid=cfg.min_valid_citations_for_valid,
        )


def get_citation_service() -> CitationAgentService:
    return CitationAgentService()
