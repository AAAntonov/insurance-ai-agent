from app.agents.knowledge.exceptions import (
    KnowledgeAgentDisabledError,
    KnowledgeAgentError,
    KnowledgeEmptyAnswerError,
    KnowledgeMissingPromptError,
    KnowledgeUnknownModelError,
)
from app.agents.knowledge.rules import process_knowledge
from app.knowledge.schemas import (
    KnowledgeAgentInput,
    KnowledgeAgentOutput,
    KnowledgeConfigResponse,
    KnowledgeRunRequest,
    KnowledgeRunResponse,
)
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.paths import get_project_root
from app.knowledge.enums import KnowledgeType
from app.services.knowledge_run_logger import log_knowledge_run
from app.tasks.enums import TaskStatus
from app.tasks.store import load_tasks

import hashlib
import uuid
from datetime import UTC, datetime


class KnowledgeAgentService:
    AGENT_ID = "knowledge"

    def _is_mock_mode(self) -> bool:
        return EnvSettings().knowledge_mock_mode

    def _load_agent_config(self):
        config = get_config()
        agent_cfg = config.agents.agents.get(self.AGENT_ID)
        if agent_cfg is None:
            raise KnowledgeAgentError("Конфигурация Knowledge Agent не найдена")
        if not agent_cfg.enabled:
            raise KnowledgeAgentDisabledError("Knowledge Agent отключён")
        if agent_cfg.model not in config.models.models:
            raise KnowledgeUnknownModelError(f"Неизвестная модель: {agent_cfg.model}")
        return config, agent_cfg

    def _load_prompt(self, prompt_path: str) -> tuple[str, str]:
        path = get_project_root() / prompt_path
        if not path.exists():
            raise KnowledgeMissingPromptError(f"Файл промпта не найден: {prompt_path}")
        content = path.read_text(encoding="utf-8")
        version = hashlib.sha256(content.encode()).hexdigest()[:12]
        return content, version

    def run(self, user_id: str, request: KnowledgeRunRequest) -> KnowledgeRunResponse:
        started = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        config, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        mock_mode = self._is_mock_mode()

        task = next((t for t in load_tasks() if t.id == request.task_id), None)
        if task is None:
            raise KnowledgeAgentError(f"Задача {request.task_id} не найдена")

        answer = request.methodologist_answer or task.methodologist_answer
        if answer is None or not answer.answer.strip():
            raise KnowledgeEmptyAnswerError("Ответ методолога пуст")

        if task.status not in (TaskStatus.ANSWERED, TaskStatus.CLOSED):
            raise KnowledgeAgentError("Задача должна быть answered или closed")

        agent_input = KnowledgeAgentInput(
            task_id=request.task_id,
            question=request.question or task.question,
            insurance_type=request.insurance_type or task.insurance_type,
            topic=request.topic or task.topic,
            methodologist_answer=answer,
            methodologist_sources=request.methodologist_sources or task.methodologist_sources,
            existing_knowledge_candidates=request.existing_knowledge_candidates,
            author_id=user_id,
        )

        output = process_knowledge(agent_input, mock_mode=mock_mode)
        finished = datetime.now(UTC)
        duration_ms = int((finished - started).total_seconds() * 1000)

        log_knowledge_run(
            run_id=run_id,
            user_id=user_id,
            task_id=request.task_id,
            started_at=started.isoformat(),
            finished_at=finished.isoformat(),
            duration_ms=duration_ms,
            recommended_action=output.recommended_action.value,
            duplicate_count=len(output.duplicate_candidates),
            target_knowledge_id=output.target_knowledge_id,
            model_id=agent_cfg.model,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            status="success",
            error_type=None,
        )

        return KnowledgeRunResponse(
            result=output,
            run_id=run_id,
            duration_ms=duration_ms,
            model_id=agent_cfg.model,
            prompt_version=prompt_version,
            mock_mode=mock_mode,
            timestamp=finished.isoformat(),
        )

    def get_config_summary(self) -> KnowledgeConfigResponse:
        _, agent_cfg = self._load_agent_config()
        _, prompt_version = self._load_prompt(agent_cfg.prompt)
        kcfg = get_config().knowledge.knowledge
        return KnowledgeConfigResponse(
            enabled=agent_cfg.enabled,
            model_id=agent_cfg.model,
            prompt_file=agent_cfg.prompt,
            prompt_version=prompt_version,
            mock_mode=self._is_mock_mode(),
            duplicate_threshold=kcfg.duplicate_threshold,
            merge_threshold=kcfg.merge_threshold,
            update_threshold=kcfg.update_threshold,
        )


def get_knowledge_agent_service() -> KnowledgeAgentService:
    return KnowledgeAgentService()
