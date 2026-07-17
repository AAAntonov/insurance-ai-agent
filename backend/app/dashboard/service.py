from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.auth.models import UserRole
from app.auth.schemas import User
from app.core.paths import get_data_dir
from app.dashboard.aggregator import aggregate_dashboard
from app.dashboard.cache import CACHE_SCHEMA_VERSION, _filter_key, cache_status, read_cache, write_cache
from app.dashboard.enums import TimeseriesInterval
from app.dashboard.loader import load_dashboard_data
from app.dashboard.schemas import (
    CacheRebuildResponse,
    CacheStatus,
    DashboardBundle,
    DashboardFilter,
    DataQualityWarning,
)
from app.dashboard.exceptions import DashboardAccessDeniedError, FeedbackAccessDeniedError, FeedbackNotAllowedError
from app.storage.json_store import atomic_write_json, backup_json, file_lock, read_json


class DashboardService:
    def _ensure_access(self, user: User) -> None:
        if user.role == UserRole.EMPLOYEE:
            raise DashboardAccessDeniedError("Dashboard недоступен сотрудникам")

    def get_bundle(
        self,
        user: User,
        filters: DashboardFilter,
        *,
        interval: TimeseriesInterval = TimeseriesInterval.DAY,
        use_cache: bool = True,
    ) -> DashboardBundle:
        self._ensure_access(user)
        raw = load_dashboard_data()
        role_scope = "admin" if user.role == UserRole.ADMIN else "methodologist"
        key = _filter_key(filters, role_scope, user.id)
        if use_cache:
            cached = read_cache(key, raw.source_mtimes)
            if cached:
                return cached
        bundle = aggregate_dashboard(raw, filters, user, interval=interval)
        write_cache(key, bundle, raw.source_mtimes)
        return bundle

    def rebuild_cache(self, user: User, filters: DashboardFilter) -> CacheRebuildResponse:
        self._ensure_access(user)
        if user.role != UserRole.ADMIN:
            raise DashboardAccessDeniedError("Только admin может пересобирать кэш")
        started = datetime.now(UTC)
        raw = load_dashboard_data()
        bundle = aggregate_dashboard(raw, filters, user, cache_hit=False)
        key = _filter_key(filters, "admin", user.id)
        write_cache(key, bundle, raw.source_mtimes)
        duration = int((datetime.now(UTC) - started).total_seconds() * 1000)
        from app.services.user_actions_logger import log_user_action

        log_user_action(
            user_id=user.id,
            user_role=user.role.value,
            action="dashboard_cache_rebuild",
            entity_type="dashboard",
            entity_id=key,
            new_state={
                "duration_ms": duration,
                "record_counts": {
                    "questions": len(raw.questions),
                    "tasks": len(raw.tasks),
                    "feedback": len(raw.feedback),
                    "runtime_runs": len(raw.runtime_runs),
                    "agent_runs": len(raw.agent_runs),
                },
                "warnings": [w.model_dump() for w in bundle.meta.warnings],
            },
        )
        return CacheRebuildResponse(
            message="Кэш dashboard пересобран",
            duration_ms=duration,
            record_counts={
                "questions": len(raw.questions),
                "tasks": len(raw.tasks),
                "feedback": len(raw.feedback),
                "runtime_runs": len(raw.runtime_runs),
                "agent_runs": len(raw.agent_runs),
            },
            warnings=bundle.meta.warnings,
        )

    def get_cache_status(self, user: User) -> CacheStatus:
        self._ensure_access(user)
        status = cache_status()
        return CacheStatus(
            exists=status.get("exists", False),
            generated_at=status.get("generated_at"),
            schema_version=status.get("schema_version") or CACHE_SCHEMA_VERSION,
            filter_key=status.get("filter_key"),
            source_mtimes=status.get("source_mtimes") or {},
        )

    def export_csv(self, user: User, filters: DashboardFilter) -> str:
        self._ensure_access(user)
        if user.role != UserRole.ADMIN:
            raise DashboardAccessDeniedError("Экспорт доступен только admin")
        bundle = self.get_bundle(user, filters, use_cache=True)
        lines = ["metric,value"]
        for field, value in bundle.summary.model_dump().items():
            lines.append(f"{field},{value}")
        lines.append("")
        lines.append("agent,total_runs,successful,failed,avg_duration_ms,p50,p95")
        for agent in bundle.agents:
            lines.append(
                f"{agent.agent_id},{agent.total_runs},{agent.successful},{agent.failed},"
                f"{agent.avg_duration_ms or ''},{agent.p50_duration_ms or ''},{agent.p95_duration_ms or ''}"
            )
        lines.append("")
        lines.append("problem_topic,score,escalations,negative_feedback")
        for topic in bundle.problem_topics:
            lines.append(f"{topic.topic},{topic.score},{topic.escalations},{topic.negative_feedback}")
        return "\n".join(lines)


class FeedbackService:
    def _path(self):
        return get_data_dir() / "feedback.json"

    def _load(self) -> list[dict[str, Any]]:
        data = read_json(self._path())
        return data if isinstance(data, list) else []

    def _save(self, records: list[dict[str, Any]]) -> None:
        path = self._path()
        with file_lock(path):
            backup_json(path)
            atomic_write_json(path, records)

    def submit(self, user: User, request) -> dict[str, Any]:
        if user.role != UserRole.EMPLOYEE:
            raise FeedbackAccessDeniedError("Только сотрудник может оставлять оценку")
        if not request.question_id and not request.run_id:
            raise FeedbackNotAllowedError("Нужен question_id или run_id")

        from app.runtime.run_store import load_run_record
        from app.services.question_service import get_question_by_id

        question = get_question_by_id(request.question_id) if request.question_id else None
        run = None
        if request.run_id:
            run = load_run_record(request.run_id)
            if run and run.get("user_id") != user.id:
                raise FeedbackAccessDeniedError("Нет доступа к run")
            if run and not question:
                qid = (run.get("state") or {}).get("question_id")
                question = get_question_by_id(qid) if qid else None
        if question and question.get("user_id") != user.id:
            raise FeedbackAccessDeniedError("Нет доступа к вопросу")
        if question and not question.get("final_answer") and not question.get("answer"):
            if not (run and run.get("status") == "completed"):
                raise FeedbackNotAllowedError("Можно оценивать только завершённые ответы")

        now = datetime.now(UTC).isoformat()
        records = self._load()
        existing = next(
            (
                r
                for r in records
                if r.get("user_id") == user.id
                and (
                    (request.question_id and r.get("question_id") == request.question_id)
                    or (request.run_id and r.get("run_id") == request.run_id)
                )
            ),
            None,
        )
        if existing:
            existing.update(
                {
                    "rating": request.rating.value,
                    "reason": request.reason.value if request.reason else None,
                    "comment": request.comment,
                    "updated_at": now,
                }
            )
            self._save(records)
            return existing

        record = {
            "id": f"fb_{uuid.uuid4().hex[:12]}",
            "question_id": request.question_id or (question or {}).get("id"),
            "run_id": request.run_id,
            "user_id": user.id,
            "rating": request.rating.value,
            "reason": request.reason.value if request.reason else None,
            "comment": request.comment,
            "created_at": now,
            "updated_at": None,
        }
        records.append(record)
        self._save(records)
        return record


def get_dashboard_service() -> DashboardService:
    return DashboardService()


def get_feedback_service() -> FeedbackService:
    return FeedbackService()
