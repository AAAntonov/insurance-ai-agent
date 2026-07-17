import hashlib
import uuid
from datetime import UTC, datetime

from app.agents.retrieval.schemas import (
    RetrievalConfigResponse,
    RetrievalRunRequest,
    RetrievalRunResponse,
    RetrievalSearchRequest,
)
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.retrieval.exceptions import (
    EmptyQuestionError,
    InvalidRouteError,
    RetrievalAgentDisabledError,
    RetrievalError,
    UnknownInsuranceTypeError,
)
from app.retrieval.index.search import search
from app.retrieval.index.store import index_exists, is_mock_mode, load_manifest
from app.retrieval.models import SearchMode, SourceType
from app.services.retrieval_run_logger import log_retrieval_run


class RetrievalAgentService:
    AGENT_ID = "retrieval"

    def _load_config(self):
        config = get_config()
        agent = config.agents.agents.get(self.AGENT_ID)
        if not agent or not agent.enabled:
            raise RetrievalAgentDisabledError("Retrieval Agent отключён")
        return config, agent

    def _validate_insurance_type(self, insurance_type: str) -> None:
        config = get_config()
        if insurance_type not in config.get_insurance_type_ids():
            raise UnknownInsuranceTypeError(f"Неизвестный insurance_type: {insurance_type}")

    def _prompt_version(self, prompt_path: str) -> str:
        path = get_project_root() / prompt_path
        if not path.exists():
            return "missing"
        return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()[:12]

    def run(self, user_id: str, request: RetrievalRunRequest) -> RetrievalRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        config, agent = self._load_config()

        question = request.question.strip()
        if not question:
            raise EmptyQuestionError("Вопрос не может быть пустым")
        if request.route and request.route != "retrieval":
            raise InvalidRouteError("Retrieval Agent доступен только при route=retrieval")

        self._validate_insurance_type(request.insurance_type)

        search_mode = SearchMode(config.storage.rag.default_search_mode)
        max_results = request.max_results or config.storage.rag.max_results_default
        source_types = request.source_types or [SourceType.DOCUMENT, SourceType.KNOWLEDGE]
        filters = request.filters or __import__(
            "app.retrieval.models", fromlist=["RetrievalFilters"]
        ).RetrievalFilters()

        result = search(
            query=question,
            insurance_type=request.insurance_type,
            max_results=max_results,
            search_mode=search_mode,
            source_types=source_types,
            filters=filters,
        )

        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)
        index_version = load_manifest().index_version if index_exists() else None

        response = RetrievalRunResponse(
            result=result,
            run_id=run_id,
            duration_ms=duration_ms,
            index_version=index_version,
            search_mode=search_mode,
            timestamp=finished.isoformat(),
            mock_mode=is_mock_mode(),
        )

        log_retrieval_run(
            run_id=run_id,
            user_id=user_id,
            question_id=request.question_id,
            insurance_type=request.insurance_type,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            search_mode=search_mode.value,
            filters_summary=filters.model_dump(mode="json"),
            returned_count=result.returned_count,
            source_ids=[s.source_id for s in result.sources],
            status="success",
            error_type=None,
            mock_mode=is_mock_mode(),
            index_version=index_version,
        )
        return response

    def run_with_error_logging(self, user_id: str, request: RetrievalRunRequest) -> RetrievalRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        try:
            return self.run(user_id, request)
        except RetrievalError as exc:
            finished = datetime.now(UTC)
            log_retrieval_run(
                run_id=run_id,
                user_id=user_id,
                question_id=request.question_id,
                insurance_type=request.insurance_type,
                started_at=started.isoformat(),
                finished_at=finished.isoformat(),
                duration_ms=int((finished - started).total_seconds() * 1000),
                search_mode=config.storage.rag.default_search_mode if (config := get_config()) else "hybrid",
                filters_summary=(request.filters.model_dump(mode="json") if request.filters else {}),
                returned_count=0,
                source_ids=[],
                status="error",
                error_type=exc.error_type,
                mock_mode=is_mock_mode(),
                index_version=None,
            )
            raise

    def test_search(self, request: RetrievalSearchRequest):
        self._validate_insurance_type(request.insurance_type)
        config = get_config()
        return search(
            query=request.query,
            insurance_type=request.insurance_type,
            max_results=request.max_results or config.storage.rag.max_results_default,
            search_mode=request.search_mode,
            source_types=request.source_types or [SourceType.DOCUMENT, SourceType.KNOWLEDGE],
            filters=request.filters or __import__(
                "app.retrieval.models", fromlist=["RetrievalFilters"]
            ).RetrievalFilters(),
        )

    def get_config_summary(self) -> RetrievalConfigResponse:
        config, agent = self._load_config()
        return RetrievalConfigResponse(
            enabled=agent.enabled,
            model_id=agent.model,
            prompt_file=agent.prompt,
            prompt_version=self._prompt_version(agent.prompt),
            default_search_mode=SearchMode(config.storage.rag.default_search_mode),
            max_results_default=config.storage.rag.max_results_default,
            mock_mode=is_mock_mode(),
            query_expansion_enabled=config.storage.query_expansion.enabled,
            chunk_size=config.storage.rag.chunk_size,
            score_threshold=config.storage.rag.score_threshold,
            evidence_min_sources=config.storage.evidence.min_sources,
            evidence_min_score=config.storage.evidence.min_score,
        )


def get_retrieval_service() -> RetrievalAgentService:
    return RetrievalAgentService()
