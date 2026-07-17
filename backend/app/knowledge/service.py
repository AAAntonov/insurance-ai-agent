import uuid
from datetime import UTC, datetime
from typing import Any, Callable

from app.agents.knowledge.schemas import KnowledgeRunRequest
from app.agents.knowledge.service import KnowledgeAgentService
from app.auth.models import UserRole
from app.auth.schemas import User
from app.core.config import get_config
from app.knowledge.duplicates import find_duplicates
from app.knowledge.enums import KnowledgeStatus, KnowledgeType, RecommendedAction
from app.knowledge.exceptions import (
    EmptyMethodologistAnswerError,
    KnowledgeAccessDeniedError,
    KnowledgeDuplicateIdError,
    KnowledgeIndexingError,
    KnowledgeInvalidTransitionError,
    KnowledgeNotFoundError,
    KnowledgeVersionError,
    TaskNotReadyForKnowledgeError,
)
from app.knowledge.models import Knowledge
from app.knowledge.schemas import (
    KnowledgeAgentOutput,
    KnowledgeApproveRequest,
    KnowledgeListFilters,
    KnowledgeMergeRequest,
    KnowledgeReindexResponse,
    KnowledgeRejectRequest,
    KnowledgeUpdateRequest,
    KnowledgeVersionsResponse,
)
from app.knowledge.store import create_knowledge_id, load_knowledge_items, mutate_knowledge
from app.knowledge.transitions import can_transition
from app.retrieval.index.builder import reindex_knowledge
from app.services.user_actions_logger import log_user_action
from app.tasks.enums import TaskStatus
from app.tasks.store import load_tasks, mutate_tasks


class KnowledgeBaseService:
    def _now(self) -> str:
        return datetime.now(UTC).isoformat()

    def _can_view(self, user: User, item: Knowledge) -> bool:
        if user.role == UserRole.ADMIN:
            return True
        if user.role == UserRole.METHODOLOGIST:
            return any(t in user.insurance_types for t in item.insurance_types)
        return False

    def _ensure_access(self, user: User, item: Knowledge) -> None:
        if not self._can_view(user, item):
            raise KnowledgeAccessDeniedError("Нет доступа к знанию")

    def _get_or_raise(self, knowledge_id: str) -> Knowledge:
        item = next((k for k in load_knowledge_items() if k.id == knowledge_id), None)
        if item is None:
            raise KnowledgeNotFoundError(f"Знание {knowledge_id} не найдено")
        return item

    def _update_item(self, knowledge_id: str, updater: Callable[[Knowledge], Knowledge]) -> Knowledge:
        result: Knowledge | None = None

        def mutator(items: list[Knowledge]) -> Knowledge:
            nonlocal result
            idx = next((i for i, k in enumerate(items) if k.id == knowledge_id), None)
            if idx is None:
                raise KnowledgeNotFoundError(f"Знание {knowledge_id} не найдено")
            result = updater(items[idx])
            items[idx] = result
            return result

        mutate_knowledge(mutator)
        assert result is not None
        return result

    def _log(self, user: User, action: str, entity_id: str, prev: dict, new: dict, comment: str | None = None):
        log_user_action(
            user_id=user.id,
            user_role=user.role.value,
            action=action,
            entity_type="knowledge",
            entity_id=entity_id,
            previous_state=prev,
            new_state=new,
            comment=comment,
        )

    def list_items(self, user: User, filters: KnowledgeListFilters) -> list[Knowledge]:
        items = load_knowledge_items()
        visible = [k for k in items if self._can_view(user, k)]
        if filters.status:
            visible = [k for k in visible if k.status == filters.status]
        if filters.insurance_type:
            visible = [k for k in visible if filters.insurance_type in k.insurance_types]
        if filters.topic:
            visible = [k for k in visible if filters.topic.lower() in k.topic.lower()]
        if filters.knowledge_type:
            visible = [k for k in visible if k.knowledge_type == filters.knowledge_type]
        if filters.author_id:
            visible = [k for k in visible if k.author_id == filters.author_id]
        if filters.search:
            q = filters.search.lower()
            visible = [k for k in visible if q in k.title.lower() or q in k.text.lower()]
        if filters.effective_on:
            visible = [k for k in visible if k.is_effective_on(filters.effective_on)]
        return sorted(visible, key=lambda k: k.updated_at, reverse=True)

    def get_item(self, user: User, knowledge_id: str) -> Knowledge:
        item = self._get_or_raise(knowledge_id)
        self._ensure_access(user, item)
        return item

    def _agent_output_to_draft(
        self,
        output: KnowledgeAgentOutput,
        *,
        task_id: str,
        question_id: str,
        author_id: str,
        action: RecommendedAction | None = None,
        target_id: str | None = None,
    ) -> Knowledge:
        now = self._now()
        rec_action = action or output.recommended_action
        source_doc = None
        if output.extracted_sources:
            source_doc = output.extracted_sources[0].document_id

        return Knowledge(
            id=create_knowledge_id(),
            title=output.candidate_title,
            text=output.candidate_text,
            short_summary=output.short_summary,
            insurance_types=output.insurance_types,
            topic=output.topic,
            knowledge_type=output.knowledge_type,
            source_task_id=task_id,
            source_question_id=question_id,
            source_document_id=source_doc,
            source_ids=[s.source_id for s in output.extracted_sources if s.source_id],
            article=output.extracted_sources[0].article if output.extracted_sources else None,
            paragraph=output.extracted_sources[0].paragraph if output.extracted_sources else None,
            page=output.extracted_sources[0].page if output.extracted_sources else None,
            version="1.0",
            status=KnowledgeStatus.DRAFT,
            effective_from=output.effective_from,
            effective_to=output.effective_to,
            author_id=author_id,
            created_at=now,
            updated_at=now,
            tags=output.tags,
            confidence=output.confidence,
            metadata={
                "recommended_action": rec_action.value,
                "target_knowledge_id": target_id or output.target_knowledge_id,
                "duplicate_candidates": [d.model_dump() for d in output.duplicate_candidates],
                "agent_warnings": output.warnings,
            },
        )

    def create_draft_from_task(self, user: User, task_id: str) -> tuple[Knowledge, KnowledgeAgentOutput]:
        task = next((t for t in load_tasks() if t.id == task_id), None)
        if task is None:
            raise KnowledgeNotFoundError(f"Задача {task_id} не найдена")
        if task.status not in (TaskStatus.ANSWERED, TaskStatus.CLOSED):
            raise TaskNotReadyForKnowledgeError("Задача должна быть answered или closed")
        if not task.methodologist_answer or not task.methodologist_answer.answer.strip():
            raise EmptyMethodologistAnswerError("Ответ методолога пуст")
        if user.role == UserRole.METHODOLOGIST and task.insurance_type not in user.insurance_types:
            raise KnowledgeAccessDeniedError("Нет доступа к insurance_type задачи")

        agent = KnowledgeAgentService()
        run = agent.run(user.id, KnowledgeRunRequest(task_id=task_id))
        output = run.result

        draft = self._agent_output_to_draft(
            output,
            task_id=task_id,
            question_id=task.question_id,
            author_id=user.id,
        )

        def mutator(items: list[Knowledge]) -> Knowledge:
            if any(k.id == draft.id for k in items):
                raise KnowledgeDuplicateIdError(f"Дубликат id: {draft.id}")
            items.append(draft)
            return draft

        saved = mutate_knowledge(mutator)
        self._log(user, "create_draft", saved.id, {}, {"status": saved.status.value})

        def task_mutator(tasks):
            for t in tasks:
                if t.id == task_id:
                    t.metadata["knowledge_candidate_id"] = saved.id
                    t.updated_at = self._now()
            return saved

        mutate_tasks(task_mutator)
        return saved, output

    def update_item(self, user: User, knowledge_id: str, request: KnowledgeUpdateRequest) -> Knowledge:
        item = self.get_item(user, knowledge_id)
        if item.status not in (KnowledgeStatus.DRAFT, KnowledgeStatus.PENDING_REVIEW):
            if user.role != UserRole.ADMIN:
                raise KnowledgeInvalidTransitionError("Редактировать можно только draft/pending_review")

        def updater(k: Knowledge) -> Knowledge:
            data = request.model_dump(exclude_unset=True)
            for key, val in data.items():
                setattr(k, key, val)
            k.updated_at = self._now()
            return k

        updated = self._update_item(knowledge_id, updater)
        self._log(user, "edit", knowledge_id, {}, {"updated": True})
        return updated

    def submit(self, user: User, knowledge_id: str) -> Knowledge:
        def updater(k: Knowledge) -> Knowledge:
            self._ensure_access(user, k)
            if not can_transition(k.status, KnowledgeStatus.PENDING_REVIEW):
                raise KnowledgeInvalidTransitionError("Нельзя отправить на review")
            prev = k.status.value
            k.status = KnowledgeStatus.PENDING_REVIEW
            k.updated_at = self._now()
            self._log(user, "submit", k.id, {"status": prev}, {"status": k.status.value})
            return k

        return self._update_item(knowledge_id, updater)

    def approve(self, user: User, knowledge_id: str, request: KnowledgeApproveRequest | None = None) -> Knowledge:
        if user.role not in (UserRole.METHODOLOGIST, UserRole.ADMIN):
            raise KnowledgeAccessDeniedError("Нет прав на подтверждение")

        def updater(k: Knowledge) -> Knowledge:
            self._ensure_access(user, k)
            if request and request.edit:
                data = request.edit.model_dump(exclude_unset=True)
                for key, val in data.items():
                    setattr(k, key, val)
            target = KnowledgeStatus.ACTIVE
            if k.status not in (KnowledgeStatus.DRAFT, KnowledgeStatus.PENDING_REVIEW):
                if user.role != UserRole.ADMIN:
                    raise KnowledgeInvalidTransitionError("Нельзя approve из текущего статуса")
            prev = k.status.value
            k.status = target
            k.approved_by = user.id
            k.approved_at = self._now()
            k.updated_at = self._now()
            self._log(user, "approve", k.id, {"status": prev}, {"status": k.status.value}, request.comment if request else None)
            return k

        approved = self._update_item(knowledge_id, updater)

        if approved.source_task_id:
            def task_mutator(tasks):
                for t in tasks:
                    if t.id == approved.source_task_id:
                        t.metadata["approved_knowledge_id"] = approved.id
                        t.updated_at = self._now()
            mutate_tasks(task_mutator)

        try:
            self.reindex(user, approved.id)
        except KnowledgeIndexingError:
            pass

        return approved

    def reject(self, user: User, knowledge_id: str, request: KnowledgeRejectRequest | None = None) -> Knowledge:
        def updater(k: Knowledge) -> Knowledge:
            self._ensure_access(user, k)
            if not can_transition(k.status, KnowledgeStatus.REJECTED):
                raise KnowledgeInvalidTransitionError("Нельзя reject из текущего статуса")
            prev = k.status.value
            k.status = KnowledgeStatus.REJECTED
            k.updated_at = self._now()
            self._log(user, "reject", k.id, {"status": prev}, {"status": k.status.value}, request.comment if request else None)
            return k

        return self._update_item(knowledge_id, updater)

    def archive(self, user: User, knowledge_id: str) -> Knowledge:
        def updater(k: Knowledge) -> Knowledge:
            self._ensure_access(user, k)
            if not can_transition(k.status, KnowledgeStatus.ARCHIVED):
                raise KnowledgeInvalidTransitionError("Нельзя archive из текущего статуса")
            prev = k.status.value
            k.status = KnowledgeStatus.ARCHIVED
            k.archived_at = self._now()
            k.updated_at = self._now()
            self._log(user, "archive", k.id, {"status": prev}, {"status": k.status.value})
            return k

        return self._update_item(knowledge_id, updater)

    @staticmethod
    def _bump_version(version: str) -> str:
        parts = version.split(".")
        try:
            major = int(parts[0])
            minor = int(parts[1]) if len(parts) > 1 else 0
            return f"{major}.{minor + 1}"
        except ValueError:
            return "2.0"

    def new_version(self, user: User, knowledge_id: str, request: KnowledgeUpdateRequest | None = None) -> Knowledge:
        old = self.get_item(user, knowledge_id)
        if old.status != KnowledgeStatus.ACTIVE:
            raise KnowledgeVersionError("Новая версия только для active")

        now = self._now()
        new_id = create_knowledge_id()
        new_version = self._bump_version(old.version)

        new_item = old.model_copy(
            update={
                "id": new_id,
                "version": new_version,
                "status": KnowledgeStatus.DRAFT,
                "supersedes_id": old.id,
                "superseded_by_id": None,
                "approved_by": None,
                "approved_at": None,
                "archived_at": None,
                "created_at": now,
                "updated_at": now,
            }
        )
        if request:
            data = request.model_dump(exclude_unset=True)
            for key, val in data.items():
                setattr(new_item, key, val)

        def mutator(items: list[Knowledge]) -> Knowledge:
            idx = next(i for i, k in enumerate(items) if k.id == old.id)
            items[idx].status = KnowledgeStatus.ARCHIVED
            items[idx].archived_at = now
            items[idx].superseded_by_id = new_id
            items[idx].updated_at = now
            items.append(new_item)
            self._log(user, "new_version", new_id, {"supersedes": old.id}, {"version": new_version})
            return new_item

        return mutate_knowledge(mutator)

    def merge(self, user: User, knowledge_id: str, request: KnowledgeMergeRequest) -> Knowledge:
        target = self.get_item(user, knowledge_id)
        source = self.get_item(user, request.source_knowledge_id)

        def updater(k: Knowledge) -> Knowledge:
            if k.id != target.id:
                return k
            k.text = f"{k.text}\n\n---\n\n{source.text}"
            k.short_summary = source.short_summary or k.short_summary
            k.tags = list(dict.fromkeys(k.tags + source.tags))
            k.updated_at = self._now()
            k.metadata["merged_from"] = source.id
            self._log(user, "merge", k.id, {}, {"merged_from": source.id}, request.comment)
            return k

        merged = self._update_item(target.id, updater)

        def archive_source(k: Knowledge) -> Knowledge:
            k.status = KnowledgeStatus.ARCHIVED
            k.archived_at = self._now()
            k.updated_at = self._now()
            k.superseded_by_id = merged.id
            return k

        self._update_item(source.id, archive_source)
        return merged

    def get_versions(self, user: User, knowledge_id: str) -> KnowledgeVersionsResponse:
        root = self.get_item(user, knowledge_id)
        chain = {root.id}
        items = load_knowledge_items()
        current = root
        while current.supersedes_id:
            chain.add(current.supersedes_id)
            current = next(k for k in items if k.id == current.supersedes_id)
        current = root
        while current.superseded_by_id:
            chain.add(current.superseded_by_id)
            current = next(k for k in items if k.id == current.superseded_by_id)
        versions = [k for k in items if k.id in chain or k.supersedes_id in chain or k.superseded_by_id in chain]
        versions = sorted({k.id: k for k in versions}.values(), key=lambda k: k.version)
        return KnowledgeVersionsResponse(knowledge_id=knowledge_id, versions=versions)

    def reindex(self, user: User, knowledge_id: str) -> KnowledgeReindexResponse:
        item = self.get_item(user, knowledge_id)
        if item.status != KnowledgeStatus.ACTIVE:
            raise KnowledgeIndexingError("Переиндексация только для active")

        try:
            result = reindex_knowledge(knowledge_id)
            now = self._now()
            warning = None
            if result.get("errors"):
                warning = "; ".join(result["errors"])

            def updater(k: Knowledge) -> Knowledge:
                k.metadata["indexed_at"] = now
                k.metadata["index_status"] = "indexed" if not warning else "indexed_with_warnings"
                k.updated_at = now
                return k

            self._update_item(knowledge_id, updater)
            self._log(user, "reindex", knowledge_id, {}, {"indexed": True})
            return KnowledgeReindexResponse(
                knowledge_id=knowledge_id,
                indexed=True,
                warning=warning,
                indexed_at=now,
            )
        except Exception as exc:
            self._log(user, "reindex", knowledge_id, {}, {"error": str(exc)})
            return KnowledgeReindexResponse(
                knowledge_id=knowledge_id,
                indexed=False,
                warning=str(exc),
            )


def get_knowledge_base_service() -> KnowledgeBaseService:
    return KnowledgeBaseService()
