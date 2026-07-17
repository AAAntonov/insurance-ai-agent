import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.agents.answer.enums import AnswerStatus
from app.agents.answer.schemas import AnswerAgentOutput, AnswerPreviewRequest, AnswerPreviewResponse, AnswerRunRequest
from app.agents.answer.service import AnswerAgentService, get_answer_service
from app.agents.citation.enums import CitationValidationStatus
from app.agents.citation.schemas import (
    CitationAgentOutput,
    CitationPreviewRequest,
    CitationPreviewResponse,
    CitationRunRequest,
)
from app.agents.citation.service import CitationAgentService, get_citation_service
from app.agents.quality.enums import QualityDecision
from app.agents.quality.schemas import QualityPreviewRequest, QualityPreviewResponse, QualityRunRequest
from app.agents.quality.service import QualityAgentService, get_quality_service
from app.agents.retrieval.schemas import RetrievalRunRequest
from app.agents.retrieval.service import RetrievalAgentService
from app.agents.router.enums import RouteType
from app.agents.router.schemas import RouterRunRequest
from app.agents.router.service import RouterAgentService, get_router_service
from app.retrieval.models import RetrievalAgentOutput, SearchMode
from app.auth.dependencies import require_any_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.services.question_service import create_question_id
from app.tasks.schemas import FromQualityRequest
from app.tasks.service import TaskService, get_task_service

router = APIRouter(prefix="/pipeline")

PipelineAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


@router.post("/answer-preview", response_model=AnswerPreviewResponse)
async def answer_preview(
    request: AnswerPreviewRequest,
    current_user: PipelineAccess,
    router_service: RouterAgentService = Depends(get_router_service),
    answer_service: AnswerAgentService = Depends(get_answer_service),
) -> AnswerPreviewResponse:
    started = datetime.now(UTC)
    preview_id = str(uuid.uuid4())

    router_response = await router_service.run(
        current_user.id,
        RouterRunRequest(
            question=request.question,
            conversation_context=request.conversation_context,
        ),
    )

    router_result = router_response.result
    if router_result.route != RouteType.RETRIEVAL or not router_result.insurance_type:
        finished = datetime.now(UTC)
        return AnswerPreviewResponse(
            router_result=router_response.model_dump(mode="json"),
            router_run_id=router_response.run_id,
            duration_ms=int((finished - started).total_seconds() * 1000),
            timestamp=finished.isoformat(),
            preview_status="router_blocked",
            message=f"Маршрут {router_result.route.value} не допускает автоматический ответ",
        )

    retrieval_service = RetrievalAgentService()
    retrieval_response = retrieval_service.run(
        current_user.id,
        RetrievalRunRequest(
            question=request.question,
            insurance_type=router_result.insurance_type,
            topic=router_result.topic,
            route="retrieval",
        ),
    )

    if not retrieval_response.result.sources:
        finished = datetime.now(UTC)
        return AnswerPreviewResponse(
            router_result=router_response.model_dump(mode="json"),
            retrieval_result=retrieval_response.model_dump(mode="json"),
            router_run_id=router_response.run_id,
            retrieval_run_id=retrieval_response.run_id,
            duration_ms=int((finished - started).total_seconds() * 1000),
            timestamp=finished.isoformat(),
            preview_status="insufficient_sources",
            message="Retrieval Agent не нашёл источников",
        )

    answer_response = await answer_service.run(
        current_user.id,
        AnswerRunRequest(
            question=request.question,
            insurance_type=router_result.insurance_type,
            topic=router_result.topic,
            conversation_context=request.conversation_context,
            retrieval_result=retrieval_response.result,
            route="retrieval",
        ),
    )

    finished = datetime.now(UTC)
    return AnswerPreviewResponse(
        router_result=router_response.model_dump(mode="json"),
        retrieval_result=retrieval_response.model_dump(mode="json"),
        answer_result=answer_response.model_dump(mode="json"),
        router_run_id=router_response.run_id,
        retrieval_run_id=retrieval_response.run_id,
        answer_run_id=answer_response.run_id,
        duration_ms=int((finished - started).total_seconds() * 1000),
        timestamp=finished.isoformat(),
        preview_status="completed",
        message=None,
    )


@router.post("/citation-preview", response_model=CitationPreviewResponse)
async def citation_preview(
    request: CitationPreviewRequest,
    current_user: PipelineAccess,
    router_service: RouterAgentService = Depends(get_router_service),
    answer_service: AnswerAgentService = Depends(get_answer_service),
    citation_service: CitationAgentService = Depends(get_citation_service),
) -> CitationPreviewResponse:
    started = datetime.now(UTC)

    router_response = await router_service.run(
        current_user.id,
        RouterRunRequest(
            question=request.question,
            conversation_context=request.conversation_context,
        ),
    )
    router_result = router_response.result
    if router_result.route != RouteType.RETRIEVAL or not router_result.insurance_type:
        finished = datetime.now(UTC)
        return CitationPreviewResponse(
            router_result=router_response.model_dump(mode="json"),
            router_run_id=router_response.run_id,
            duration_ms=int((finished - started).total_seconds() * 1000),
            timestamp=finished.isoformat(),
            preview_status="router_blocked",
            message=f"Маршрут {router_result.route.value} не допускает автоматический ответ",
        )

    retrieval_service = RetrievalAgentService()
    retrieval_response = retrieval_service.run(
        current_user.id,
        RetrievalRunRequest(
            question=request.question,
            insurance_type=router_result.insurance_type,
            topic=router_result.topic,
            route="retrieval",
        ),
    )
    if not retrieval_response.result.sources:
        finished = datetime.now(UTC)
        return CitationPreviewResponse(
            router_result=router_response.model_dump(mode="json"),
            retrieval_result=retrieval_response.model_dump(mode="json"),
            router_run_id=router_response.run_id,
            retrieval_run_id=retrieval_response.run_id,
            duration_ms=int((finished - started).total_seconds() * 1000),
            timestamp=finished.isoformat(),
            preview_status="insufficient_sources",
            message="Retrieval Agent не нашёл источников",
        )

    answer_response = await answer_service.run(
        current_user.id,
        AnswerRunRequest(
            question=request.question,
            insurance_type=router_result.insurance_type,
            topic=router_result.topic,
            conversation_context=request.conversation_context,
            retrieval_result=retrieval_response.result,
            route="retrieval",
        ),
    )

    citation_response = citation_service.run(
        current_user.id,
        CitationRunRequest(
            question=request.question,
            insurance_type=router_result.insurance_type,
            answer_result=answer_response.result,
            retrieval_result=retrieval_response.result,
        ),
    )

    finished = datetime.now(UTC)
    return CitationPreviewResponse(
        router_result=router_response.model_dump(mode="json"),
        retrieval_result=retrieval_response.model_dump(mode="json"),
        answer_result=answer_response.model_dump(mode="json"),
        citation_result=citation_response.model_dump(mode="json"),
        router_run_id=router_response.run_id,
        retrieval_run_id=retrieval_response.run_id,
        answer_run_id=answer_response.run_id,
        citation_run_id=citation_response.run_id,
        duration_ms=int((finished - started).total_seconds() * 1000),
        timestamp=finished.isoformat(),
        preview_status="completed",
        message=None,
    )


@router.post("/quality-preview", response_model=QualityPreviewResponse)
async def quality_preview(
    request: QualityPreviewRequest,
    current_user: PipelineAccess,
    router_service: RouterAgentService = Depends(get_router_service),
    answer_service: AnswerAgentService = Depends(get_answer_service),
    citation_service: CitationAgentService = Depends(get_citation_service),
    quality_service: QualityAgentService = Depends(get_quality_service),
    task_service: TaskService = Depends(get_task_service),
) -> QualityPreviewResponse:
    started = datetime.now(UTC)
    question_id = create_question_id()

    router_response = await router_service.run(
        current_user.id,
        RouterRunRequest(
            question=request.question,
            conversation_context=request.conversation_context,
            question_id=question_id,
        ),
    )
    router_result = router_response.result

    retrieval_response = None
    answer_response = None
    citation_response = None

    if router_result.route == RouteType.RETRIEVAL and router_result.insurance_type:
        retrieval_service = RetrievalAgentService()
        retrieval_response = retrieval_service.run(
            current_user.id,
            RetrievalRunRequest(
                question=request.question,
                insurance_type=router_result.insurance_type,
                topic=router_result.topic,
                route="retrieval",
            ),
        )
        if retrieval_response.result.sources:
            answer_response = await answer_service.run(
                current_user.id,
                AnswerRunRequest(
                    question=request.question,
                    insurance_type=router_result.insurance_type,
                    topic=router_result.topic,
                    conversation_context=request.conversation_context,
                    retrieval_result=retrieval_response.result,
                    route="retrieval",
                ),
            )
            citation_response = citation_service.run(
                current_user.id,
                CitationRunRequest(
                    question=request.question,
                    insurance_type=router_result.insurance_type,
                    answer_result=answer_response.result,
                    retrieval_result=retrieval_response.result,
                ),
            )

    empty_retrieval = RetrievalAgentOutput(
        query=request.question,
        insurance_type=router_result.insurance_type or "unknown",
        sources=[],
        total_candidates=0,
        returned_count=0,
        search_mode=SearchMode.HYBRID,
        sufficient_evidence=False,
        evidence_summary="",
    )
    empty_answer = AnswerAgentOutput(
        answer="",
        short_answer="",
        status=AnswerStatus.INSUFFICIENT_EVIDENCE,
        insurance_type=router_result.insurance_type or "unknown",
        topic=router_result.topic or "",
    )
    empty_citation = CitationAgentOutput(
        validation_status=CitationValidationStatus.INVALID,
        insurance_type=router_result.insurance_type or "unknown",
    )

    quality_response = quality_service.run(
        current_user.id,
        QualityRunRequest(
            question=request.question,
            question_id=question_id,
            router_result=router_result,
            retrieval_result=retrieval_response.result if retrieval_response else empty_retrieval,
            answer_result=answer_response.result if answer_response else empty_answer,
            citation_result=citation_response.result if citation_response else empty_citation,
        ),
    )

    task_result = None
    if quality_response.result.decision == QualityDecision.ESCALATE_METHODOLOGIST:
        task_result = task_service.create_from_quality(
            current_user,
            FromQualityRequest(
                question_id=question_id,
                employee_id=current_user.id,
                question=request.question,
                router_result=router_result,
                retrieval_result=retrieval_response.result if retrieval_response else empty_retrieval,
                answer_result=answer_response.result if answer_response else empty_answer,
                citation_result=citation_response.result if citation_response else empty_citation,
                quality_result=quality_response.result,
            ),
        )

    finished = datetime.now(UTC)
    message = quality_response.result.user_message
    if task_result and task_result.task:
        message = f"{message} Задача {task_result.task.id} создана."
    return QualityPreviewResponse(
        router_result=router_response.model_dump(mode="json"),
        retrieval_result=retrieval_response.model_dump(mode="json") if retrieval_response else None,
        answer_result=answer_response.model_dump(mode="json") if answer_response else None,
        citation_result=citation_response.model_dump(mode="json") if citation_response else None,
        quality_result=quality_response.model_dump(mode="json"),
        router_run_id=router_response.run_id,
        retrieval_run_id=retrieval_response.run_id if retrieval_response else None,
        answer_run_id=answer_response.run_id if answer_response else None,
        citation_run_id=citation_response.run_id if citation_response else None,
        quality_run_id=quality_response.run_id,
        duration_ms=int((finished - started).total_seconds() * 1000),
        timestamp=finished.isoformat(),
        preview_status="completed",
        decision=quality_response.result.decision.value,
        message=message,
    )
