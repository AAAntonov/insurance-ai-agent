import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Callable

from app.agents.quality.enums import QualityDecision
from app.agents.quality.schemas import QualityAgentOutput
from app.auth.models import UserRole
from app.auth.schemas import User
from app.auth.service import get_user_by_id, get_valid_insurance_type_ids
from app.core.config import get_config
from app.services.question_service import save_methodologist_answer_to_question, upsert_question_from_pipeline
from app.services.user_actions_logger import log_user_action
from app.tasks.enums import OPEN_TASK_STATUSES, TaskPriority, TaskStatus
from app.tasks.exceptions import (
    EmptyAnswerError,
    InvalidStatusTransitionError,
    TaskAccessDeniedError,
    TaskAlreadyClaimedError,
    TaskNotFoundError,
    TaskWrongGroupError,
    UnknownGroupError,
    UnknownInsuranceTypeError,
    UserNotFoundError,
)
from app.tasks.models import AuditLogEntry, MethodologistAnswer, Task, TaskComment
from app.tasks.schemas import (
    AssignTaskRequest,
    ClarificationRequest,
    ClarificationResponseRequest,
    CloseTaskRequest,
    DraftAnswerRequest,
    FromQualityRequest,
    FromQualityResponse,
    SlaStatus,
    StatusChangeRequest,
    SubmitAnswerRequest,
    TaskListFilters,
    TaskListResponse,
    TaskSummaryCounts,
    TaskWithSla,
)
from app.tasks.store import create_task_id, load_tasks, mutate_tasks
from app.tasks.transitions import can_transition


class TaskService:
    def _now(self) -> str:
        return datetime.now(UTC).isoformat()

    def _group_ids(self) -> set[str]:
        return {g.id for g in get_config().methodologist_groups.groups}

    def _validate_group(self, group_id: str) -> None:
        if group_id not in self._group_ids():
            raise UnknownGroupError(f"Неизвестная группа методолога: {group_id}")

    def _validate_insurance_type(self, insurance_type: str) -> None:
        if insurance_type not in get_valid_insurance_type_ids():
            raise UnknownInsuranceTypeError(f"Неизвестный вид страхования: {insurance_type}")

    def _methodologist_groups_for_user(self, user: User) -> set[str]:
        groups: set[str] = set()
        for group in get_config().methodologist_groups.groups:
            if any(t in user.insurance_types for t in group.insurance_types):
                groups.add(group.id)
        return groups

    def _can_view_task(self, user: User, task: Task) -> bool:
        if user.role == UserRole.ADMIN:
            return True
        if user.role == UserRole.EMPLOYEE:
            return task.employee_id == user.id
        if user.role == UserRole.METHODOLOGIST:
            if task.assigned_to == user.id:
                return True
            if task.insurance_type in user.insurance_types:
                return True
            user_groups = self._methodologist_groups_for_user(user)
            return task.methodologist_group in user_groups
        return False

    def _can_modify_task(self, user: User, task: Task) -> bool:
        if user.role == UserRole.ADMIN:
            return True
        if user.role == UserRole.METHODOLOGIST:
            return self._can_view_task(user, task)
        return False

    def _ensure_methodologist_access(self, user: User, task: Task) -> None:
        if not self._can_view_task(user, task):
            raise TaskAccessDeniedError("Нет доступа к задаче")
        if user.role == UserRole.METHODOLOGIST and task.assigned_to and task.assigned_to != user.id:
            if task.status in (TaskStatus.IN_PROGRESS, TaskStatus.WAITING_FOR_CLARIFICATION):
                raise TaskAlreadyClaimedError("Задача уже принята другим методологом")

    def _ensure_group_access(self, user: User, task: Task) -> None:
        if user.role == UserRole.ADMIN:
            return
        if user.role != UserRole.METHODOLOGIST:
            raise TaskAccessDeniedError("Нет доступа")
        user_groups = self._methodologist_groups_for_user(user)
        if task.methodologist_group not in user_groups and task.insurance_type not in user.insurance_types:
            raise TaskWrongGroupError("Задача не принадлежит вашей группе")

    def _append_audit(
        self,
        task: Task,
        *,
        user: User,
        action: str,
        previous: dict[str, Any],
        new: dict[str, Any],
        comment: str | None = None,
    ) -> None:
        entry = AuditLogEntry(
            id=str(uuid.uuid4()),
            timestamp=self._now(),
            user_id=user.id,
            user_role=user.role.value,
            action=action,
            previous_state=previous,
            new_state=new,
            comment=comment,
        )
        task.audit_log.append(entry)
        log_user_action(
            user_id=user.id,
            user_role=user.role.value,
            action=action,
            entity_type="task",
            entity_id=task.id,
            previous_state=previous,
            new_state=new,
            comment=comment,
        )

    def _calc_due_at(self, priority: TaskPriority, created_at: str) -> str:
        sla = get_config().tasks.tasks.sla_hours
        hours = sla.get(priority.value, sla.get("normal", 24))
        base = datetime.fromisoformat(created_at)
        return (base + timedelta(hours=hours)).isoformat()

    def compute_sla_status(self, task: Task) -> SlaStatus:
        if not task.due_at:
            return SlaStatus(due_at=None, status="on_time", hours_remaining=None)
        due = datetime.fromisoformat(task.due_at)
        now = datetime.now(UTC)
        remaining = (due - now).total_seconds() / 3600
        if task.status in (TaskStatus.CLOSED, TaskStatus.CANCELLED):
            return SlaStatus(due_at=task.due_at, status="on_time", hours_remaining=remaining)
        if remaining < 0:
            status = "overdue"
        elif remaining <= 2:
            status = "due_soon"
        else:
            status = "on_time"
        return SlaStatus(due_at=task.due_at, status=status, hours_remaining=round(remaining, 2))

    def _with_sla(self, task: Task) -> TaskWithSla:
        data = task.model_dump()
        data["sla_status"] = self.compute_sla_status(task)
        return TaskWithSla.model_validate(data)

    def _build_summaries(self, request: FromQualityRequest) -> dict[str, str]:
        router = request.router_result
        retrieval = request.retrieval_result
        answer = request.answer_result
        citation = request.citation_result
        quality = request.quality_result
        return {
            "router_summary": (
                f"route={router.route.value}; insurance={router.insurance_type}; "
                f"topic={router.topic}; confidence={router.routing_confidence.value}"
            ),
            "retrieval_summary": (
                f"sufficient={retrieval.sufficient_evidence}; sources={retrieval.returned_count}; "
                f"{retrieval.evidence_summary[:200]}"
            ),
            "answer_summary": f"status={answer.status.value}; short={answer.short_answer[:200]}",
            "citation_summary": (
                f"status={citation.validation_status.value}; verified={citation.verified_citations_count}; "
                f"invalid={citation.invalid_citations_count}"
            ),
            "escalation_reason": quality.retry_reason or quality.user_message,
            "ai_answer": answer.answer[:500] if answer.answer else "",
            "source_ids": list(dict.fromkeys(answer.used_source_ids + [s.source_id for s in retrieval.sources])),
        }

    def create_from_quality(self, user: User, request: FromQualityRequest) -> FromQualityResponse:
        quality = request.quality_result
        if quality.decision != QualityDecision.ESCALATE_METHODOLOGIST:
            return FromQualityResponse(skipped=True, reason="decision is not escalate_methodologist")

        group = quality.methodologist_group
        if not group:
            group = get_config().quality.quality.fallback_methodologist_group
        self._validate_group(group)

        insurance_type = request.router_result.insurance_type or request.answer_result.insurance_type
        if not insurance_type:
            return FromQualityResponse(skipped=True, reason="insurance_type not defined")
        self._validate_insurance_type(insurance_type)

        summaries = self._build_summaries(request)
        priority = request.priority or TaskPriority(get_config().tasks.tasks.default_priority)
        now = self._now()

        upsert_question_from_pipeline(
            question_id=request.question_id,
            user_id=request.employee_id,
            question=request.question,
            router_result=request.router_result,
            answer_result=request.answer_result,
            quality_result=quality,
            task_status="escalated",
        )

        response_task_id: str | None = None

        def mutator(tasks: list[Task]) -> FromQualityResponse:
            nonlocal response_task_id
            existing = next(
                (t for t in tasks if t.question_id == request.question_id and t.is_open()),
                None,
            )
            if existing:
                prev = {"status": existing.status.value, "assigned_to": existing.assigned_to}
                existing.updated_at = now
                existing.escalation_reason = summaries["escalation_reason"]
                existing.quality_decision = quality.decision.value
                existing.quality_status = quality.quality_status.value
                existing.router_summary = summaries["router_summary"]
                existing.retrieval_summary = summaries["retrieval_summary"]
                existing.answer_summary = summaries["answer_summary"]
                existing.citation_summary = summaries["citation_summary"]
                existing.ai_answer = summaries["ai_answer"]
                existing.source_ids = summaries["source_ids"]
                existing.methodologist_group = group
                if request.metadata:
                    existing.metadata.update(request.metadata)
                self._append_audit(
                    existing,
                    user=user,
                    action="task_re_escalated",
                    previous=prev,
                    new={"status": existing.status.value, "quality_decision": quality.decision.value},
                )
                response_task_id = existing.id
                return FromQualityResponse(task=existing, created=False, updated=True)

            task = Task(
                id=create_task_id(),
                question_id=request.question_id,
                created_at=now,
                updated_at=now,
                created_by=user.id,
                insurance_type=insurance_type,
                topic=request.router_result.topic or request.answer_result.topic or "",
                methodologist_group=group,
                priority=priority,
                status=TaskStatus.NEW,
                escalation_reason=summaries["escalation_reason"],
                quality_decision=quality.decision.value,
                quality_status=quality.quality_status.value,
                question=request.question,
                router_summary=summaries["router_summary"],
                retrieval_summary=summaries["retrieval_summary"],
                answer_summary=summaries["answer_summary"],
                citation_summary=summaries["citation_summary"],
                ai_answer=summaries["ai_answer"],
                source_ids=summaries["source_ids"],
                employee_id=request.employee_id,
                due_at=self._calc_due_at(priority, now),
                metadata=request.metadata,
            )
            self._append_audit(
                task,
                user=user,
                action="task_created",
                previous={},
                new={"status": task.status.value, "methodologist_group": group},
            )
            tasks.append(task)
            response_task_id = task.id
            return FromQualityResponse(task=task, created=True)

        result = mutate_tasks(mutator)
        if response_task_id:
            upsert_question_from_pipeline(
                question_id=request.question_id,
                user_id=request.employee_id,
                question=request.question,
                task_id=response_task_id,
                task_status="escalated",
            )
        return result

    def list_tasks(self, user: User, filters: TaskListFilters) -> TaskListResponse:
        if user.role == UserRole.EMPLOYEE:
            raise TaskAccessDeniedError("Сотрудник не имеет доступа к очереди задач")

        tasks = load_tasks()
        visible = [t for t in tasks if self._can_view_task(user, t)]
        filtered = self._apply_filters(visible, filters)
        counts = self._build_counts(visible)
        return TaskListResponse(
            tasks=[self._with_sla(t) for t in filtered],
            total=len(filtered),
            counts=counts,
        )

    def _apply_filters(self, tasks: list[Task], filters: TaskListFilters) -> list[Task]:
        result = tasks
        if filters.status:
            result = [t for t in result if t.status == filters.status]
        if filters.insurance_type:
            result = [t for t in result if t.insurance_type == filters.insurance_type]
        if filters.methodologist_group:
            result = [t for t in result if t.methodologist_group == filters.methodologist_group]
        if filters.assigned_to:
            result = [t for t in result if t.assigned_to == filters.assigned_to]
        if filters.priority:
            result = [t for t in result if t.priority == filters.priority]
        if filters.date_from:
            result = [t for t in result if datetime.fromisoformat(t.created_at) >= filters.date_from]
        if filters.date_to:
            result = [t for t in result if datetime.fromisoformat(t.created_at) <= filters.date_to]
        if filters.search:
            q = filters.search.lower()
            result = [
                t for t in result
                if q in t.question.lower() or q in t.topic.lower() or q in t.id.lower()
            ]
        return sorted(result, key=lambda t: t.created_at, reverse=True)

    def _build_counts(self, tasks: list[Task]) -> TaskSummaryCounts:
        counts = TaskSummaryCounts()
        for t in tasks:
            setattr(counts, t.status.value, getattr(counts, t.status.value) + 1)
            sla = self.compute_sla_status(t)
            if sla.status == "overdue" and t.is_open():
                counts.overdue += 1
        return counts

    def get_task(self, user: User, task_id: str) -> TaskWithSla:
        task = self._get_task_or_raise(task_id)
        if not self._can_view_task(user, task):
            raise TaskAccessDeniedError("Нет доступа к задаче")
        return self._with_sla(task)

    def _get_task_or_raise(self, task_id: str) -> Task:
        task = next((t for t in load_tasks() if t.id == task_id), None)
        if task is None:
            raise TaskNotFoundError(f"Задача {task_id} не найдена")
        return task

    def _update_task(self, task_id: str, updater: Callable[[Task], Task]) -> Task:
        result: Task | None = None

        def mutator(tasks: list[Task]) -> Task:
            nonlocal result
            idx = next((i for i, t in enumerate(tasks) if t.id == task_id), None)
            if idx is None:
                raise TaskNotFoundError(f"Задача {task_id} не найдена")
            result = updater(tasks[idx])
            tasks[idx] = result
            return result

        mutate_tasks(mutator)
        assert result is not None
        return result

    def claim_task(self, user: User, task_id: str) -> TaskWithSla:
        if user.role != UserRole.METHODOLOGIST:
            raise TaskAccessDeniedError("Только методолог может принять задачу")

        def updater(task: Task) -> Task:
            self._ensure_group_access(user, task)
            if task.assigned_to and task.assigned_to != user.id:
                raise TaskAlreadyClaimedError("Задача уже принята")
            if task.status not in (TaskStatus.NEW, TaskStatus.ASSIGNED):
                raise InvalidStatusTransitionError(f"Нельзя принять задачу в статусе {task.status.value}")
            prev = {"status": task.status.value, "assigned_to": task.assigned_to}
            task.assigned_to = user.id
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = task.started_at or self._now()
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="task_claimed", previous=prev,
                new={"status": task.status.value, "assigned_to": user.id},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def release_task(self, user: User, task_id: str) -> TaskWithSla:
        def updater(task: Task) -> Task:
            self._ensure_methodologist_access(user, task)
            if user.role == UserRole.METHODOLOGIST and task.assigned_to != user.id:
                raise TaskAccessDeniedError("Можно освободить только свою задачу")
            prev = {"status": task.status.value, "assigned_to": task.assigned_to}
            task.assigned_to = None
            if task.status == TaskStatus.IN_PROGRESS:
                task.status = TaskStatus.NEW
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="task_released", previous=prev,
                new={"status": task.status.value, "assigned_to": None},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def assign_task(self, user: User, task_id: str, request: AssignTaskRequest) -> TaskWithSla:
        if user.role != UserRole.ADMIN:
            raise TaskAccessDeniedError("Только admin может назначать задачи")
        target = get_user_by_id(request.methodologist_id)
        if target is None or not target.active:
            raise UserNotFoundError(f"Пользователь {request.methodologist_id} не найден")
        if target.role != UserRole.METHODOLOGIST:
            raise TaskAccessDeniedError("Можно назначить только методолога")

        def updater(task: Task) -> Task:
            prev = {"assigned_to": task.assigned_to, "status": task.status.value}
            task.assigned_to = target.id
            if task.status == TaskStatus.NEW:
                task.status = TaskStatus.ASSIGNED
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="task_assigned", previous=prev,
                new={"assigned_to": target.id, "status": task.status.value},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def change_status(self, user: User, task_id: str, request: StatusChangeRequest) -> TaskWithSla:
        def updater(task: Task) -> Task:
            self._ensure_methodologist_access(user, task)
            if not can_transition(task.status, request.status, user_role=user.role):
                raise InvalidStatusTransitionError(
                    f"Переход {task.status.value} → {request.status.value} запрещён"
                )
            prev = {"status": task.status.value}
            task.status = request.status
            task.updated_at = self._now()
            if request.status == TaskStatus.IN_PROGRESS and not task.started_at:
                task.started_at = self._now()
            self._append_audit(
                task, user=user, action="status_changed", previous=prev,
                new={"status": task.status.value}, comment=request.comment,
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def save_draft(self, user: User, task_id: str, request: DraftAnswerRequest) -> TaskWithSla:
        def updater(task: Task) -> Task:
            self._ensure_methodologist_access(user, task)
            if user.role == UserRole.METHODOLOGIST and task.assigned_to != user.id:
                raise TaskAccessDeniedError("Сначала примите задачу")
            answer = MethodologistAnswer(
                answer=request.answer,
                short_answer=request.short_answer,
                sources=request.sources,
                expert_comment=request.expert_comment,
                is_expert_opinion=request.is_expert_opinion,
                requires_knowledge_update=request.requires_knowledge_update,
                knowledge_candidate_title=request.knowledge_candidate_title,
                knowledge_candidate_summary=request.knowledge_candidate_summary,
                used_source_ids=request.used_source_ids,
                draft=True,
            )
            task.methodologist_answer = answer
            task.methodologist_sources = request.sources
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="draft_saved", previous={}, new={"draft": True},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def submit_answer(self, user: User, task_id: str, request: SubmitAnswerRequest) -> TaskWithSla:
        if not request.answer.strip() or not request.short_answer.strip():
            raise EmptyAnswerError("Ответ и краткий ответ обязательны")

        def updater(task: Task) -> Task:
            self._ensure_methodologist_access(user, task)
            if user.role == UserRole.METHODOLOGIST and task.assigned_to != user.id:
                raise TaskAccessDeniedError("Сначала примите задачу")
            now = self._now()
            answer = MethodologistAnswer(
                answer=request.answer.strip(),
                short_answer=request.short_answer.strip(),
                sources=request.sources,
                expert_comment=request.expert_comment,
                is_expert_opinion=request.is_expert_opinion,
                requires_knowledge_update=request.requires_knowledge_update,
                knowledge_candidate_title=request.knowledge_candidate_title,
                knowledge_candidate_summary=request.knowledge_candidate_summary,
                used_source_ids=request.used_source_ids,
                draft=False,
                submitted_at=now,
            )
            prev = {"status": task.status.value}
            task.methodologist_answer = answer
            task.methodologist_sources = request.sources
            task.status = TaskStatus.ANSWERED
            task.answered_at = now
            task.updated_at = now
            self._append_audit(
                task, user=user, action="answer_submitted", previous=prev,
                new={"status": task.status.value},
            )
            save_methodologist_answer_to_question(
                question_id=task.question_id,
                task_id=task.id,
                answer=answer,
                methodologist_id=user.id,
            )
            runtime_run_id = task.metadata.get("runtime_run_id")
            if runtime_run_id:
                try:
                    import asyncio

                    from app.auth.service import get_user_by_id
                    from app.runtime.schemas import ResumeRunRequest
                    from app.runtime.service import RuntimeService

                    employee = get_user_by_id(task.employee_id)
                    resume_user = employee or user
                    runtime = RuntimeService()

                    async def _resume():
                        return await runtime.resume_run(
                            resume_user,
                            runtime_run_id,
                            ResumeRunRequest(task_id=task.id),
                        )

                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        asyncio.run(_resume())
                    else:
                        loop.create_task(_resume())
                except Exception:
                    pass
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def request_clarification(self, user: User, task_id: str, request: ClarificationRequest) -> TaskWithSla:
        def updater(task: Task) -> Task:
            self._ensure_methodologist_access(user, task)
            if user.role == UserRole.METHODOLOGIST and task.assigned_to != user.id:
                raise TaskAccessDeniedError("Сначала примите задачу")
            prev = {"status": task.status.value}
            task.status = TaskStatus.WAITING_FOR_CLARIFICATION
            task.clarification_question = request.clarification_question
            task.clarification_requested_at = self._now()
            task.clarification_requested_by = user.id
            task.updated_at = self._now()
            if request.comment:
                task.comments.append(
                    TaskComment(
                        id=str(uuid.uuid4()),
                        user_id=user.id,
                        user_role=user.role.value,
                        text=request.comment,
                        created_at=self._now(),
                    )
                )
            self._append_audit(
                task, user=user, action="clarification_requested", previous=prev,
                new={"status": task.status.value}, comment=request.clarification_question,
            )
            return task

        task = self._with_sla(self._update_task(task_id, updater))
        updated = self._get_task_or_raise(task_id)
        upsert_question_from_pipeline(
            question_id=updated.question_id,
            user_id=updated.employee_id,
            question=updated.question,
            clarification_question=updated.clarification_question,
            task_status="waiting_for_clarification",
        )
        return task

    def submit_clarification_response(
        self, user: User, task_id: str, request: ClarificationResponseRequest
    ) -> TaskWithSla:
        def updater(task: Task) -> Task:
            if user.role != UserRole.EMPLOYEE or task.employee_id != user.id:
                raise TaskAccessDeniedError("Только автор вопроса может ответить")
            if task.status != TaskStatus.WAITING_FOR_CLARIFICATION:
                raise InvalidStatusTransitionError("Задача не ожидает уточнения")
            prev = {"status": task.status.value}
            task.clarification_response = request.clarification_response
            task.clarification_responded_at = self._now()
            task.status = TaskStatus.IN_PROGRESS
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="clarification_responded", previous=prev,
                new={"status": task.status.value},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def close_task(self, user: User, task_id: str, request: CloseTaskRequest) -> TaskWithSla:
        cfg = get_config().tasks.tasks

        def updater(task: Task) -> Task:
            if user.role == UserRole.METHODOLOGIST:
                if not cfg.allow_methodologist_close:
                    raise TaskAccessDeniedError("Методолог не может закрывать задачи")
                if task.assigned_to != user.id:
                    raise TaskAccessDeniedError("Можно закрыть только свою задачу")
            elif user.role not in (UserRole.ADMIN, UserRole.METHODOLOGIST):
                raise TaskAccessDeniedError("Нет прав на закрытие")
            if task.status not in (TaskStatus.ANSWERED, TaskStatus.IN_PROGRESS, TaskStatus.NEW, TaskStatus.ASSIGNED):
                if user.role != UserRole.ADMIN or task.status == TaskStatus.CANCELLED:
                    raise InvalidStatusTransitionError("Задачу нельзя закрыть в текущем статусе")
            prev = {"status": task.status.value}
            task.status = TaskStatus.CLOSED
            task.closed_at = self._now()
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="task_closed", previous=prev,
                new={"status": task.status.value}, comment=request.comment,
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))

    def get_history(self, user: User, task_id: str) -> Task:
        task = self._get_task_or_raise(task_id)
        if not self._can_view_task(user, task):
            raise TaskAccessDeniedError("Нет доступа к истории")
        return task

    def change_priority(self, user: User, task_id: str, priority: TaskPriority) -> TaskWithSla:
        if user.role != UserRole.ADMIN:
            raise TaskAccessDeniedError("Только admin может менять приоритет")

        def updater(task: Task) -> Task:
            prev = {"priority": task.priority.value}
            task.priority = priority
            task.due_at = self._calc_due_at(priority, task.created_at)
            task.updated_at = self._now()
            self._append_audit(
                task, user=user, action="priority_changed", previous=prev,
                new={"priority": priority.value},
            )
            return task

        return self._with_sla(self._update_task(task_id, updater))


def get_task_service() -> TaskService:
    return TaskService()

