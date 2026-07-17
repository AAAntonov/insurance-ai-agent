from app.agents.answer.enums import AnswerStatus
from app.agents.citation.enums import CitationValidationStatus
from app.agents.quality.enums import CheckStatus, QualityDecision, QualityStatus
from app.agents.quality.schemas import (
    AttemptCounters,
    QualityAgentInput,
    QualityAgentOutput,
    QualityIssue,
    Scorecard,
    ScorecardItem,
)
from app.agents.router.enums import RouteType
from app.core.config import get_config


def _resolve_methodologist_group(router_group: str | None, insurance_type: str | None) -> tuple[str | None, list[str]]:
    config = get_config()
    qcfg = config.quality.quality
    warnings: list[str] = []
    group_ids = {g.id for g in config.methodologist_groups.groups}

    if router_group and router_group in group_ids:
        return router_group, warnings

    if insurance_type:
        mapped = config.get_methodologist_group_for_insurance(insurance_type)
        if mapped:
            if router_group and router_group not in group_ids:
                warnings.append(f"Неизвестная группа методолога: {router_group}, использована {mapped}")
            return mapped, warnings

    fallback = qcfg.fallback_methodologist_group
    if fallback in group_ids:
        warnings.append(f"Использована fallback-группа методолога: {fallback}")
        return fallback, warnings

    warnings.append("Группа методолога не определена")
    return None, warnings


def _build_scorecard(agent_input: QualityAgentInput) -> tuple[Scorecard, list[QualityIssue]]:
    weights = get_config().quality.quality.scorecard_weights
    router = agent_input.router_result
    retrieval = agent_input.retrieval_result
    answer = agent_input.answer_result
    citation = agent_input.citation_result
    issues: list[QualityIssue] = []

    if router.route == RouteType.RETRIEVAL and router.insurance_type:
        routing = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Маршрут retrieval с определённым insurance_type",
            weight=weights.routing_correctness,
            numeric_score=1.0,
        )
    elif router.route == RouteType.CLARIFICATION:
        routing = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Требуется уточнение маршрута",
            weight=weights.routing_correctness,
            numeric_score=0.5,
        )
    else:
        routing = ScorecardItem(
            status=CheckStatus.FAIL,
            reason=f"Маршрут {router.route.value} не подходит для автоматического ответа",
            weight=weights.routing_correctness,
            numeric_score=0.0,
        )
        issues.append(QualityIssue(code="routing", message=routing.reason, severity=CheckStatus.FAIL))

    if retrieval.sufficient_evidence and retrieval.returned_count > 0:
        evidence = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Достаточно доказательств",
            weight=weights.evidence_sufficiency,
            numeric_score=1.0,
        )
    elif retrieval.returned_count > 0:
        evidence = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Источники найдены, но доказательств недостаточно",
            weight=weights.evidence_sufficiency,
            numeric_score=0.5,
        )
        issues.append(QualityIssue(code="evidence", message=evidence.reason, severity=CheckStatus.WARNING))
    else:
        evidence = ScorecardItem(
            status=CheckStatus.FAIL,
            reason="Источники не найдены",
            weight=weights.evidence_sufficiency,
            numeric_score=0.0,
        )
        issues.append(QualityIssue(code="evidence", message=evidence.reason, severity=CheckStatus.FAIL))

    if answer.status == AnswerStatus.ANSWERED:
        relevance = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Ответ сформирован",
            weight=weights.answer_relevance,
            numeric_score=1.0,
        )
    elif answer.status == AnswerStatus.CLARIFICATION_REQUIRED:
        relevance = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Требуется уточнение",
            weight=weights.answer_relevance,
            numeric_score=0.4,
        )
    else:
        relevance = ScorecardItem(
            status=CheckStatus.FAIL,
            reason=f"Статус ответа: {answer.status.value}",
            weight=weights.answer_relevance,
            numeric_score=0.0,
        )

    if answer.short_answer.strip():
        completeness = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Краткий ответ присутствует",
            weight=weights.answer_completeness,
            numeric_score=1.0,
        )
    else:
        completeness = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Краткий ответ пуст",
            weight=weights.answer_completeness,
            numeric_score=0.3,
        )

    if citation.validation_status == CitationValidationStatus.VALID:
        cite = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Citations валидны",
            weight=weights.citation_validity,
            numeric_score=1.0,
        )
    elif citation.validation_status == CitationValidationStatus.PARTIALLY_VALID:
        cite = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Citations частично валидны",
            weight=weights.citation_validity,
            numeric_score=0.5,
        )
        issues.append(QualityIssue(code="citation", message=cite.reason, severity=CheckStatus.WARNING))
    else:
        cite = ScorecardItem(
            status=CheckStatus.FAIL,
            reason="Citations невалидны",
            weight=weights.citation_validity,
            numeric_score=0.0,
        )
        issues.append(QualityIssue(code="citation", message=cite.reason, severity=CheckStatus.FAIL))

    archived = [s for s in retrieval.sources if s.status != "active"]
    if archived and get_config().quality.quality.escalate_on_archived_source:
        freshness = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Обнаружены архивные источники",
            weight=weights.source_freshness,
            numeric_score=0.4,
        )
        issues.append(QualityIssue(code="freshness", message=freshness.reason, severity=CheckStatus.WARNING))
    else:
        freshness = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Источники актуальны",
            weight=weights.source_freshness,
            numeric_score=1.0,
        )

    ins = router.insurance_type or answer.insurance_type
    consistent = (
        ins
        and answer.insurance_type == ins
        and retrieval.insurance_type == ins
        and citation.insurance_type == ins
    )
    consistency = ScorecardItem(
        status=CheckStatus.PASS if consistent else CheckStatus.FAIL,
        reason="insurance_type согласован" if consistent else "insurance_type не согласован",
        weight=weights.consistency,
        numeric_score=1.0 if consistent else 0.0,
    )
    if not consistent:
        issues.append(QualityIssue(code="consistency", message=consistency.reason, severity=CheckStatus.FAIL))

    if answer.unsupported_claims or citation.needs_methodologist:
        safety = ScorecardItem(
            status=CheckStatus.WARNING,
            reason="Есть неподтверждённые выводы или риски",
            weight=weights.safety,
            numeric_score=0.4,
        )
        issues.append(QualityIssue(code="safety", message=safety.reason, severity=CheckStatus.WARNING))
    else:
        safety = ScorecardItem(
            status=CheckStatus.PASS,
            reason="Критических рисков не обнаружено",
            weight=weights.safety,
            numeric_score=1.0,
        )

    return Scorecard(
        routing_correctness=routing,
        evidence_sufficiency=evidence,
        answer_relevance=relevance,
        answer_completeness=completeness,
        citation_validity=cite,
        source_freshness=freshness,
        consistency=consistency,
        safety=safety,
    ), issues


def evaluate_quality(agent_input: QualityAgentInput) -> QualityAgentOutput:
    qcfg = get_config().quality.quality
    counters = agent_input.attempt_counters
    max_retrieval = qcfg.max_retrieval_attempts
    max_answer = qcfg.max_answer_attempts

    scorecard, issues = _build_scorecard(agent_input)
    warnings: list[str] = []
    router = agent_input.router_result
    retrieval = agent_input.retrieval_result
    answer = agent_input.answer_result
    citation = agent_input.citation_result

    group, group_warnings = _resolve_methodologist_group(
        router.methodologist_group, router.insurance_type or answer.insurance_type
    )
    warnings.extend(group_warnings)

    decision: QualityDecision
    quality_status: QualityStatus
    retry_target: str | None = None
    retry_reason: str | None = None
    clarification_question: str | None = None
    user_message = ""

    if router.route == RouteType.UNSUPPORTED:
        decision = QualityDecision.UNSUPPORTED
        quality_status = QualityStatus.FAILED
        user_message = "Этот вид страхования пока не поддерживается."
    elif router.route == RouteType.CLARIFICATION:
        decision = QualityDecision.ASK_CLARIFICATION
        quality_status = QualityStatus.INSUFFICIENT_DATA
        clarification_question = router.clarification_question or answer.follow_up_question
        user_message = clarification_question or "Уточните, пожалуйста, ваш вопрос."
    elif answer.status == AnswerStatus.CLARIFICATION_REQUIRED:
        decision = QualityDecision.ASK_CLARIFICATION
        quality_status = QualityStatus.INSUFFICIENT_DATA
        clarification_question = answer.follow_up_question
        user_message = clarification_question or "Требуется уточнение для формирования ответа."
    elif router.route == RouteType.METHODOLOGIST:
        decision = QualityDecision.ESCALATE_METHODOLOGIST
        quality_status = QualityStatus.FAILED
        user_message = "Недостаточно подтверждённых данных. Запрос передан методологу."
    elif not retrieval.sufficient_evidence or not retrieval.sources:
        if counters.retrieval_attempts < max_retrieval:
            decision = QualityDecision.RETRY_RETRIEVAL
            quality_status = QualityStatus.INSUFFICIENT_DATA
            retry_target = "retrieval"
            retry_reason = "Недостаточно доказательств в retrieval"
            user_message = "Повторный поиск источников."
        else:
            decision = QualityDecision.ESCALATE_METHODOLOGIST
            quality_status = QualityStatus.FAILED
            user_message = "Недостаточно подтверждённых данных. Запрос передан методологу."
    elif answer.status == AnswerStatus.INSUFFICIENT_EVIDENCE:
        if counters.retrieval_attempts < max_retrieval:
            decision = QualityDecision.RETRY_RETRIEVAL
            quality_status = QualityStatus.INSUFFICIENT_DATA
            retry_target = "retrieval"
            retry_reason = "Answer сообщил о недостаточности данных"
            user_message = "Повторный поиск источников."
        else:
            decision = QualityDecision.ESCALATE_METHODOLOGIST
            quality_status = QualityStatus.FAILED
            user_message = "Недостаточно подтверждённых данных. Запрос передан методологу."
    elif citation.validation_status == CitationValidationStatus.INVALID:
        if counters.answer_attempts < max_answer:
            decision = QualityDecision.RETRY_ANSWER
            quality_status = QualityStatus.FAILED
            retry_target = "answer"
            retry_reason = "Citations невалидны"
            user_message = "Повторное формирование ответа."
        else:
            decision = QualityDecision.ESCALATE_METHODOLOGIST
            quality_status = QualityStatus.FAILED
            user_message = "Недостаточно подтверждённых данных. Запрос передан методологу."
    elif citation.validation_status == CitationValidationStatus.PARTIALLY_VALID:
        if qcfg.thresholds.partial_citation_escalate or not qcfg.allow_partial_citations:
            decision = QualityDecision.ESCALATE_METHODOLOGIST
            quality_status = QualityStatus.PASSED_WITH_WARNINGS
            user_message = "Недостаточно подтверждённых данных. Запрос передан методологу."
        else:
            decision = QualityDecision.DELIVER_ANSWER
            quality_status = QualityStatus.PASSED_WITH_WARNINGS
            user_message = "Ответ сформирован с предупреждениями по источникам."
            warnings.append("Citations частично валидны")
    elif answer.status == AnswerStatus.ANSWERED and citation.validation_status == CitationValidationStatus.VALID:
        decision = QualityDecision.DELIVER_ANSWER
        quality_status = QualityStatus.PASSED
        user_message = "Ответ сформирован и подтверждён источниками."
    else:
        decision = QualityDecision.FAIL
        quality_status = QualityStatus.FAILED
        user_message = "Не удалось принять решение по качеству ответа."

    needs_methodologist = decision in (
        QualityDecision.ESCALATE_METHODOLOGIST,
        QualityDecision.FAIL,
    ) or answer.needs_methodologist or citation.needs_methodologist

    if decision == QualityDecision.DELIVER_ANSWER and warnings:
        quality_status = QualityStatus.PASSED_WITH_WARNINGS

    return QualityAgentOutput(
        decision=decision,
        quality_status=quality_status,
        scorecard=scorecard,
        issues=issues,
        retry_target=retry_target,
        retry_reason=retry_reason,
        needs_methodologist=needs_methodologist,
        methodologist_group=group if needs_methodologist or decision == QualityDecision.ESCALATE_METHODOLOGIST else None,
        clarification_question=clarification_question,
        user_message=user_message,
        warnings=warnings,
    )
