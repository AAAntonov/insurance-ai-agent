from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth.dependencies import get_current_user, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.dashboard.enums import TimeseriesInterval
from app.dashboard.exceptions import DashboardAccessDeniedError
from app.dashboard.schemas import (
    AgentMetric,
    AnswerMetrics,
    CacheRebuildResponse,
    CacheStatus,
    CitationMetrics,
    DashboardFilter,
    DashboardSummary,
    DocumentMetrics,
    FeedbackAnalytics,
    KnowledgeMetrics,
    MethodologistMetrics,
    ProblemTopic,
    QualityMetrics,
    RetrievalMetrics,
    RouterMetrics,
    TimeSeriesPoint,
)
from app.dashboard.service import DashboardService, get_dashboard_service

router = APIRouter(prefix="/dashboard")

DashboardUser = Annotated[User, Depends(get_current_user)]


def _filters(
    date_from: str | None = None,
    date_to: str | None = None,
    insurance_type: str | None = None,
    topic: str | None = None,
    methodologist_group: str | None = None,
    methodologist_id: str | None = None,
    run_status: str | None = None,
    task_status: str | None = None,
    answer_type: str | None = None,
    graph_version: str | None = None,
) -> DashboardFilter:
    return DashboardFilter(
        date_from=date_from,
        date_to=date_to,
        insurance_type=insurance_type,
        topic=topic,
        methodologist_group=methodologist_group,
        methodologist_id=methodologist_id,
        run_status=run_status,
        task_status=task_status,
        answer_type=answer_type,
        graph_version=graph_version,
    )


def _handle(exc: Exception) -> HTTPException:
    if isinstance(exc, DashboardAccessDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
) -> DashboardSummary:
    try:
        return service.get_bundle(current_user, filters).summary
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/timeseries")
def dashboard_timeseries(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    interval: TimeseriesInterval = TimeseriesInterval.DAY,
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters, interval=interval).timeseries
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/agents", response_model=list[AgentMetric])
def dashboard_agents(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).agents
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/retrieval", response_model=RetrievalMetrics)
def dashboard_retrieval(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).retrieval
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/quality")
def dashboard_quality(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        bundle = service.get_bundle(current_user, filters)
        return {"router": bundle.router.model_dump(), "answer": bundle.answer.model_dump(), "citation": bundle.citation.model_dump(), "quality": bundle.quality.model_dump()}
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/tasks", response_model=list[MethodologistMetrics])
def dashboard_tasks(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).methodologists
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/knowledge", response_model=KnowledgeMetrics)
def dashboard_knowledge(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).knowledge
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/documents", response_model=DocumentMetrics)
def dashboard_documents(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).documents
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/feedback", response_model=FeedbackAnalytics)
def dashboard_feedback(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).feedback
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/problem-topics", response_model=list[ProblemTopic])
def dashboard_problem_topics(
    current_user: DashboardUser,
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_bundle(current_user, filters).problem_topics
    except Exception as exc:
        raise _handle(exc) from exc


@router.post("/cache/rebuild", response_model=CacheRebuildResponse)
def rebuild_cache(
    current_user: Annotated[User, Depends(require_role(UserRole.ADMIN))],
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.rebuild_cache(current_user, filters)
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/cache/status", response_model=CacheStatus)
def cache_status_endpoint(
    current_user: DashboardUser,
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        return service.get_cache_status(current_user)
    except Exception as exc:
        raise _handle(exc) from exc


@router.get("/export.csv")
def export_csv(
    current_user: Annotated[User, Depends(require_role(UserRole.ADMIN))],
    filters: DashboardFilter = Depends(_filters),
    service: DashboardService = Depends(get_dashboard_service),
):
    try:
        content = service.export_csv(current_user, filters)
        return Response(content=content, media_type="text/csv")
    except Exception as exc:
        raise _handle(exc) from exc
