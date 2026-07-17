from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any

from app.auth.schemas import User
from app.auth.models import UserRole
from app.core.config import get_config
from app.dashboard.enums import TimeseriesInterval
from app.dashboard.loader import LoadedDashboardData
from app.dashboard.schemas import (
    AgentMetric,
    AnswerMetrics,
    CitationMetrics,
    DashboardBundle,
    DashboardFilter,
    DashboardMeta,
    DashboardSummary,
    DataQualityWarning,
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
from app.dashboard.utils import bucket_period, duration_ms, in_date_range, parse_dt, percentile, top_counts
from app.tasks.enums import OPEN_TASK_STATUSES, TaskStatus


def _methodologist_groups(user: User) -> set[str]:
    groups: set[str] = set()
    for group in get_config().methodologist_groups.groups:
        if any(t in user.insurance_types for t in group.insurance_types):
            groups.add(group.id)
    return groups


def _scope_insurance_types(user: User) -> set[str] | None:
    if user.role == UserRole.ADMIN:
        return None
    if user.role == UserRole.METHODOLOGIST:
        return set(user.insurance_types)
    return set()


def _matches_scope_insurance(insurance_type: str | None, allowed: set[str] | None) -> bool:
    if allowed is None:
        return True
    if not insurance_type:
        return False
    return insurance_type in allowed


def _task_in_scope(task: dict[str, Any], user: User, allowed: set[str] | None, groups: set[str]) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if task.get("insurance_type") in (user.insurance_types or []):
        return True
    return task.get("methodologist_group") in groups


def _apply_filters(
    data: LoadedDashboardData,
    filters: DashboardFilter,
    user: User,
) -> LoadedDashboardData:
    allowed = _scope_insurance_types(user)
    groups = _methodologist_groups(user)

    def q_ok(item: dict[str, Any]) -> bool:
        ts = item.get("created_at") or item.get("updated_at") or item.get("routed_at")
        if not in_date_range(ts, filters.date_from, filters.date_to):
            return False
        if filters.insurance_type and item.get("insurance_type") != filters.insurance_type:
            return False
        if filters.topic and item.get("topic") != filters.topic:
            return False
        if not _matches_scope_insurance(item.get("insurance_type"), allowed):
            return False
        return True

    questions = [q for q in data.questions if q_ok(q)]
    tasks = [
        t
        for t in data.tasks
        if _task_in_scope(t, user, allowed, groups)
        and in_date_range(t.get("created_at"), filters.date_from, filters.date_to)
        and (not filters.insurance_type or t.get("insurance_type") == filters.insurance_type)
        and (not filters.topic or t.get("topic") == filters.topic)
        and (not filters.methodologist_group or t.get("methodologist_group") == filters.methodologist_group)
        and (not filters.methodologist_id or t.get("assigned_to") == filters.methodologist_id)
        and (not filters.task_status or t.get("status") == filters.task_status)
    ]

    run_ids = set()
    runtime_runs = []
    for run in data.runtime_runs:
        state = run.get("state") or {}
        ts = run.get("created_at")
        if not in_date_range(ts, filters.date_from, filters.date_to):
            continue
        ins = state.get("insurance_type") or (state.get("router_result") or {}).get("insurance_type")
        if filters.insurance_type and ins != filters.insurance_type:
            continue
        if not _matches_scope_insurance(ins, allowed):
            continue
        if filters.run_status and run.get("status") != filters.run_status:
            continue
        if filters.graph_version and run.get("graph_version") != filters.graph_version:
            continue
        if filters.answer_type:
            fat = state.get("final_answer_type")
            if fat != filters.answer_type:
                continue
        runtime_runs.append(run)
        run_ids.add(run.get("run_id"))

    feedback = [
        f
        for f in data.feedback
        if in_date_range(f.get("created_at"), filters.date_from, filters.date_to)
        and (not filters.insurance_type or f.get("insurance_type") == filters.insurance_type)
    ]

    knowledge = [
        k
        for k in data.knowledge
        if in_date_range(k.get("created_at"), filters.date_from, filters.date_to)
        and (not filters.insurance_type or filters.insurance_type in (k.get("insurance_types") or []))
        and _matches_scope_insurance((k.get("insurance_types") or [None])[0], allowed)
    ]

    documents = [
        d
        for d in data.documents
        if (not filters.insurance_type or filters.insurance_type in (d.get("insurance_types") or []))
        and _matches_scope_insurance((d.get("insurance_types") or [None])[0], allowed)
    ]

    agent_runs = [
        r
        for r in data.agent_runs
        if in_date_range(r.get("started_at"), filters.date_from, filters.date_to)
        and (not filters.insurance_type or r.get("insurance_type") == filters.insurance_type)
        and _matches_scope_insurance(r.get("insurance_type"), allowed)
    ]

    return LoadedDashboardData(
        questions=questions,
        tasks=tasks,
        feedback=feedback,
        knowledge=knowledge,
        documents=documents,
        runtime_runs=runtime_runs,
        runtime_events=[e for e in data.runtime_events if e.get("run_id") in run_ids or not run_ids],
        agent_runs=agent_runs,
        user_actions=data.user_actions,
        warnings=data.warnings,
        source_mtimes=data.source_mtimes,
    )


def aggregate_dashboard(
    raw: LoadedDashboardData,
    filters: DashboardFilter,
    user: User,
    *,
    cache_hit: bool = False,
    interval: TimeseriesInterval = TimeseriesInterval.DAY,
) -> DashboardBundle:
    data = _apply_filters(raw, filters, user)
    now = datetime.now(UTC).isoformat()
    warnings = [DataQualityWarning(**w) for w in data.warnings]

    # --- Summary ---
    employee_ids = {q.get("user_id") for q in data.questions if q.get("user_id")}
    completed_runs = [r for r in data.runtime_runs if r.get("status") == "completed"]
    auto_answers = [
        r
        for r in completed_runs
        if (r.get("state") or {}).get("final_answer_type") == "automated"
    ]
    escalated = [
        r
        for r in data.runtime_runs
        if r.get("status") == "waiting_for_methodologist"
        or (r.get("state") or {}).get("quality_result", {}).get("decision") == "escalate_methodologist"
    ]
    unsupported = [r for r in data.runtime_runs if r.get("status") == "unsupported"]
    clarification = [r for r in data.runtime_runs if r.get("status") == "waiting_for_clarification"]
    failed = [r for r in data.runtime_runs if r.get("status") == "failed"]

    positive = sum(1 for f in data.feedback if f.get("rating") == "positive")
    negative = sum(1 for f in data.feedback if f.get("rating") == "negative")
    total_fb = positive + negative

    response_times = []
    for run in completed_runs:
        ms = duration_ms(run.get("created_at"), run.get("completed_at") or run.get("updated_at"))
        if ms is not None:
            response_times.append(ms)

    meth_times = []
    for task in data.tasks:
        if task.get("status") in (TaskStatus.ANSWERED.value, TaskStatus.CLOSED.value):
            ms = duration_ms(task.get("created_at"), task.get("answered_at") or task.get("closed_at"))
            if ms is not None:
                meth_times.append(ms)

    open_tasks = [t for t in data.tasks if t.get("status") in {s.value for s in OPEN_TASK_STATUSES}]
    overdue_tasks = []
    now_dt = datetime.now(UTC)
    for task in open_tasks:
        due = parse_dt(task.get("due_at"))
        if due and due < now_dt:
            overdue_tasks.append(task)

    active_knowledge = [k for k in data.knowledge if k.get("status") == "active"]
    active_docs = [d for d in data.documents if d.get("status") == "active"]

    summary = DashboardSummary(
        total_requests=len(data.questions) or len(data.runtime_runs),
        unique_employees=len(employee_ids),
        completed_runs=len(completed_runs),
        successful_automatic_answers=len(auto_answers),
        escalated_to_methodologist=len(escalated),
        unsupported=len(unsupported),
        clarification=len(clarification),
        failed=len(failed),
        positive_ratings=positive,
        negative_ratings=negative,
        positive_rating_ratio=(positive / total_fb) if total_fb else None,
        automatic_answer_ratio=(len(auto_answers) / len(completed_runs)) if completed_runs else None,
        avg_full_response_time_ms=(sum(response_times) / len(response_times)) if response_times else None,
        median_full_response_time_ms=percentile(response_times, 50),
        avg_methodologist_response_time_ms=(sum(meth_times) / len(meth_times)) if meth_times else None,
        open_tasks=len(open_tasks),
        overdue_tasks=len(overdue_tasks),
        active_knowledge_count=len(active_knowledge),
        active_documents_count=len(active_docs),
        new_knowledge_in_period=len(data.knowledge),
    )

    # --- Agent metrics ---
    agent_ids = ["router", "retrieval", "answer", "citation", "quality", "knowledge"]
    agents: list[AgentMetric] = []
    run_participation: Counter[str] = Counter()
    for event in data.runtime_events:
        run_participation[event.get("node_id", "")] += 1

    for agent_id in agent_ids:
        runs = [r for r in data.agent_runs if r.get("agent_id") == agent_id]
        durations = [float(r["duration_ms"]) for r in runs if r.get("duration_ms") is not None]
        errors: Counter[str] = Counter()
        for r in runs:
            if r.get("error_type"):
                errors[r["error_type"]] += 1
        agents.append(
            AgentMetric(
                agent_id=agent_id,
                total_runs=len(runs),
                successful=sum(1 for r in runs if r.get("status") in ("success", "passed", "answered", "valid")),
                failed=sum(1 for r in runs if r.get("status") in ("failed", "error", "invalid")),
                avg_duration_ms=(sum(durations) / len(durations)) if durations else None,
                p50_duration_ms=percentile(durations, 50),
                p95_duration_ms=percentile(durations, 95),
                mock_runs=sum(1 for r in runs if r.get("mock_mode")),
                real_runs=sum(1 for r in runs if not r.get("mock_mode")),
                retries=sum(1 for r in runs if "retry" in str(r.get("status", "")).lower()),
                error_types=dict(errors),
                participation_in_runs=run_participation.get(agent_id, 0),
            )
        )

    # --- Router ---
    router_runs = [r for r in data.agent_runs if r.get("agent_id") == "router"]
    by_ins: Counter[str] = Counter()
    by_route: Counter[str] = Counter()
    by_conf: Counter[str] = Counter()
    for r in router_runs:
        out = r.get("output") or {}
        if out.get("insurance_type"):
            by_ins[out["insurance_type"]] += 1
        if out.get("route"):
            by_route[out["route"]] += 1
        if out.get("routing_confidence"):
            by_conf[out["routing_confidence"]] += 1
    total_router = len(router_runs) or 1
    router = RouterMetrics(
        by_insurance_type=dict(by_ins),
        by_route=dict(by_route),
        confidence_distribution=dict(by_conf),
        clarification_rate=by_route.get("clarification", 0) / total_router,
        unsupported_rate=by_route.get("unsupported", 0) / total_router,
        methodologist_route_rate=by_route.get("methodologist", 0) / total_router,
    )

    # --- Retrieval ---
    retrieval_runs = [r for r in data.agent_runs if r.get("agent_id") == "retrieval"]
    doc_usage: Counter[str] = Counter()
    know_usage: Counter[str] = Counter()
    scores: list[float] = []
    returned_counts: list[float] = []
    empty = 0
    sufficient = 0
    modes: Counter[str] = Counter()
    for r in retrieval_runs:
        if r.get("search_mode"):
            modes[r["search_mode"]] += 1
        rc = r.get("returned_count")
        if rc is not None:
            returned_counts.append(float(rc))
            if rc == 0:
                empty += 1
        for sid in r.get("source_ids") or []:
            if sid.startswith("doc-"):
                doc_usage[sid.split("_")[0]] += 1
            elif sid.startswith("know-"):
                know_usage[sid.split("_")[0]] += 1
    for run in data.runtime_runs:
        rr = (run.get("state") or {}).get("retrieval_result") or {}
        if rr.get("sufficient_evidence"):
            sufficient += 1
        for src in rr.get("sources") or []:
            if src.get("score") is not None:
                scores.append(float(src["score"]))
            if src.get("document_id"):
                doc_usage[src["document_id"]] += 1
            if src.get("knowledge_id"):
                know_usage[src["knowledge_id"]] += 1

    retrieval = RetrievalMetrics(
        sufficient_evidence_rate=(sufficient / len(data.runtime_runs)) if data.runtime_runs else None,
        avg_returned_count=(sum(returned_counts) / len(returned_counts)) if returned_counts else None,
        avg_score=(sum(scores) / len(scores)) if scores else None,
        by_search_mode=dict(modes),
        empty_results_rate=(empty / len(retrieval_runs)) if retrieval_runs else None,
        top_documents=top_counts(doc_usage),
        top_knowledge=top_counts(know_usage),
        questions_without_sources=empty,
    )

    # --- Answer / Citation / Quality ---
    answer_runs = [r for r in data.agent_runs if r.get("agent_id") == "answer"]
    answer = AnswerMetrics(
        answered=sum(1 for r in answer_runs if r.get("status") == "answered"),
        insufficient_evidence=sum(1 for r in answer_runs if r.get("status") == "insufficient_evidence"),
        clarification_required=sum(1 for r in answer_runs if r.get("status") == "clarification_required"),
        needs_methodologist=sum(1 for r in answer_runs if r.get("needs_methodologist")),
        unsupported_claims_count=sum(int(r.get("unsupported_claims_count") or 0) for r in answer_runs),
    )

    citation_runs = [r for r in data.agent_runs if r.get("agent_id") == "citation"]
    citation = CitationMetrics(
        valid=sum(1 for r in citation_runs if r.get("validation_status") == "valid"),
        partially_valid=sum(1 for r in citation_runs if r.get("validation_status") == "partially_valid"),
        invalid=sum(1 for r in citation_runs if r.get("validation_status") == "invalid"),
        hallucinated_sources=sum(int(r.get("hallucinated_count") or 0) for r in citation_runs),
        invalid_metadata_count=sum(int(r.get("invalid_metadata_count") or 0) for r in citation_runs),
    )

    quality_runs = [r for r in data.agent_runs if r.get("agent_id") == "quality"]
    q_counter: Counter[str] = Counter(r.get("decision", "unknown") for r in quality_runs)
    quality = QualityMetrics(
        deliver_answer=q_counter.get("deliver_answer", 0),
        retry_retrieval=q_counter.get("retry_retrieval", 0),
        retry_answer=q_counter.get("retry_answer", 0),
        escalate_methodologist=q_counter.get("escalate_methodologist", 0),
        ask_clarification=q_counter.get("ask_clarification", 0),
        unsupported=q_counter.get("unsupported", 0),
        fail=q_counter.get("fail", 0),
    )

    # --- Methodologists ---
    meth_ids = {t.get("assigned_to") for t in data.tasks if t.get("assigned_to")}
    methodologists: list[MethodologistMetrics] = []
    for meth_id in sorted(meth_ids):
        mtasks = [t for t in data.tasks if t.get("assigned_to") == meth_id]
        claim_times = []
        response_times_m = []
        sla_ok = 0
        sla_total = 0
        for t in mtasks:
            if t.get("started_at"):
                ms = duration_ms(t.get("created_at"), t.get("started_at"))
                if ms is not None:
                    claim_times.append(ms)
            if t.get("answered_at"):
                ms = duration_ms(t.get("created_at"), t.get("answered_at"))
                if ms is not None:
                    response_times_m.append(ms)
            if t.get("due_at") and t.get("answered_at"):
                sla_total += 1
                if parse_dt(t["answered_at"]) <= parse_dt(t["due_at"]):
                    sla_ok += 1
        methodologists.append(
            MethodologistMetrics(
                methodologist_id=meth_id,
                received_tasks=len([t for t in data.tasks if t.get("assigned_to") in (None, meth_id)]),
                claimed_tasks=len(mtasks),
                answered_tasks=sum(1 for t in mtasks if t.get("status") == TaskStatus.ANSWERED.value),
                closed_tasks=sum(1 for t in mtasks if t.get("status") == TaskStatus.CLOSED.value),
                overdue_tasks=sum(
                    1
                    for t in mtasks
                    if t.get("due_at")
                    and parse_dt(t["due_at"])
                    and parse_dt(t["due_at"]) < now_dt
                    and t.get("status") in {s.value for s in OPEN_TASK_STATUSES}
                ),
                avg_time_to_claim_ms=(sum(claim_times) / len(claim_times)) if claim_times else None,
                avg_response_time_ms=(sum(response_times_m) / len(response_times_m)) if response_times_m else None,
                sla_compliance_rate=(sla_ok / sla_total) if sla_total else None,
                knowledge_created=sum(
                    1 for k in data.knowledge if k.get("author_id") == meth_id and k.get("status") == "draft"
                ),
                knowledge_approved=sum(1 for k in data.knowledge if k.get("approved_by") == meth_id),
            )
        )

    # --- Knowledge ---
    status_counter: Counter[str] = Counter(k.get("status", "unknown") for k in data.knowledge)
    by_ins_k: Counter[str] = Counter()
    by_type_k: Counter[str] = Counter()
    for k in data.knowledge:
        for ins in k.get("insurance_types") or []:
            by_ins_k[ins] += 1
        if k.get("knowledge_type"):
            by_type_k[k["knowledge_type"]] += 1
    knowledge = KnowledgeMetrics(
        draft=status_counter.get("draft", 0),
        pending_review=status_counter.get("pending_review", 0),
        active=status_counter.get("active", 0),
        archived=status_counter.get("archived", 0),
        rejected=status_counter.get("rejected", 0),
        by_insurance_type=dict(by_ins_k),
        by_knowledge_type=dict(by_type_k),
        new_versions=sum(1 for k in data.knowledge if k.get("supersedes_id")),
        duplicate_candidates_found=sum(
            len((k.get("metadata") or {}).get("duplicate_candidates") or []) for k in data.knowledge
        ),
        create_decisions=sum(
            1 for k in data.knowledge if (k.get("metadata") or {}).get("recommended_action") == "create_new"
        ),
        update_decisions=sum(
            1 for k in data.knowledge if (k.get("metadata") or {}).get("recommended_action") == "update_existing"
        ),
        merge_decisions=sum(
            1 for k in data.knowledge if (k.get("metadata") or {}).get("recommended_action") == "merge_with_existing"
        ),
        unused_count=sum(1 for k in data.knowledge if k.get("status") == "active"),
        expired_count=sum(
            1
            for k in data.knowledge
            if k.get("effective_to") and parse_dt(k["effective_to"]) and parse_dt(k["effective_to"]) < now_dt
        ),
    )

    # --- Documents ---
    doc_status: Counter[str] = Counter(d.get("status", "unknown") for d in data.documents)
    doc_usage_all: Counter[str] = Counter()
    for r in data.agent_runs:
        if r.get("agent_id") == "retrieval":
            for sid in r.get("source_ids") or []:
                if sid.startswith("doc-"):
                    doc_usage_all[sid.split("_")[0]] += 1
    documents = DocumentMetrics(
        active=doc_status.get("active", 0),
        archived=doc_status.get("archived", 0),
        index_errors=sum(1 for d in data.documents if (d.get("metadata") or {}).get("index_error")),
        total_chunks=sum(int((d.get("metadata") or {}).get("chunk_count") or 0) for d in data.documents),
        last_indexed_at=max((d.get("indexed_at") for d in data.documents if d.get("indexed_at")), default=None),
        top_used=top_counts(doc_usage_all),
        unused_count=sum(1 for d in data.documents if d["id"] not in doc_usage_all and d.get("status") == "active"),
        expired_count=sum(
            1
            for d in data.documents
            if d.get("effective_to") and parse_dt(d["effective_to"]) and parse_dt(d["effective_to"]) < now_dt
        ),
        missing_version_or_period=sum(1 for d in data.documents if not d.get("version") or not d.get("effective_from")),
        missing_text_count=sum(1 for d in data.documents if (d.get("metadata") or {}).get("text_extracted") is False),
    )

    # --- Feedback analytics ---
    fb_reasons: Counter[str] = Counter()
    fb_ins: Counter[str] = Counter()
    negative_details: list[dict[str, Any]] = []
    q_map = {q["id"]: q for q in data.questions if q.get("id")}
    for fb in data.feedback:
        if fb.get("reason"):
            fb_reasons[fb["reason"]] += 1
        q = q_map.get(fb.get("question_id", ""), {})
        if q.get("insurance_type"):
            fb_ins[q["insurance_type"]] += 1
        if fb.get("rating") == "negative":
            negative_details.append(
                {
                    "feedback_id": fb.get("id"),
                    "question_id": fb.get("question_id"),
                    "reason": fb.get("reason"),
                    "insurance_type": q.get("insurance_type"),
                    "topic": q.get("topic"),
                    "quality_decision": q.get("quality_decision"),
                    "final_answer_type": q.get("final_answer_type"),
                    "task_id": q.get("task_id"),
                }
            )
    feedback_analytics = FeedbackAnalytics(
        positive=positive,
        negative=negative,
        by_reason=dict(fb_reasons),
        by_insurance_type=dict(fb_ins),
        negative_details=negative_details[:50],
    )

    # --- Problem topics ---
    topic_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {"escalations": 0, "negative_feedback": 0, "insufficient_evidence": 0, "invalid_citation": 0, "retries": 0, "unanswered": 0, "insurance_type": None})
    for q in data.questions:
        topic = q.get("topic") or "unknown"
        bucket = topic_stats[topic]
        bucket["insurance_type"] = q.get("insurance_type")
        if q.get("quality_decision") == "escalate_methodologist":
            bucket["escalations"] += 1
        if q.get("answer_status") == "insufficient_evidence":
            bucket["insufficient_evidence"] += 1
        if not q.get("final_answer") and not q.get("answer"):
            bucket["unanswered"] += 1
    for fb in data.feedback:
        if fb.get("rating") == "negative":
            q = q_map.get(fb.get("question_id", ""), {})
            topic = q.get("topic") or "unknown"
            topic_stats[topic]["negative_feedback"] += 1
    for r in data.agent_runs:
        if r.get("agent_id") == "quality" and r.get("decision") in ("retry_retrieval", "retry_answer"):
            topic_stats["unknown"]["retries"] += 1
        if r.get("agent_id") == "citation" and r.get("validation_status") == "invalid":
            topic_stats["unknown"]["invalid_citation"] += 1

    problem_topics = sorted(
        [
            ProblemTopic(
                topic=topic,
                insurance_type=stats.get("insurance_type"),
                escalations=stats["escalations"],
                negative_feedback=stats["negative_feedback"],
                insufficient_evidence=stats["insufficient_evidence"],
                invalid_citation=stats["invalid_citation"],
                retries=stats["retries"],
                unanswered=stats["unanswered"],
                score=stats["escalations"] * 3 + stats["negative_feedback"] * 2 + stats["insufficient_evidence"] + stats["invalid_citation"] + stats["retries"] + stats["unanswered"],
            )
            for topic, stats in topic_stats.items()
        ],
        key=lambda x: -x.score,
    )[:20]

    # --- Timeseries ---
    def build_series(items: list[dict[str, Any]], ts_field: str) -> list[TimeSeriesPoint]:
        buckets: Counter[str] = Counter()
        for item in items:
            dt = parse_dt(item.get(ts_field))
            if dt:
                buckets[bucket_period(dt, interval.value)] += 1
        return [TimeSeriesPoint(period=p, value=float(v)) for p, v in sorted(buckets.items())]

    timeseries = {
        "requests": build_series(data.questions or data.runtime_runs, "created_at"),
        "automatic_answers": build_series(auto_answers, "created_at"),
        "escalations": build_series(escalated, "created_at"),
        "ratings": build_series(data.feedback, "created_at"),
        "tasks": build_series(data.tasks, "created_at"),
        "knowledge": build_series(data.knowledge, "created_at"),
        "avg_response_time": [],
    }
    rt_buckets: dict[str, list[float]] = defaultdict(list)
    for run in completed_runs:
        dt = parse_dt(run.get("created_at"))
        ms = duration_ms(run.get("created_at"), run.get("completed_at") or run.get("updated_at"))
        if dt and ms is not None:
            rt_buckets[bucket_period(dt, interval.value)].append(ms)
    timeseries["avg_response_time"] = [
        TimeSeriesPoint(period=p, value=sum(v) / len(v)) for p, v in sorted(rt_buckets.items())
    ]

    role_scope = "admin" if user.role == UserRole.ADMIN else "methodologist"
    return DashboardBundle(
        meta=DashboardMeta(
            generated_at=now,
            cache_hit=cache_hit,
            warnings=warnings,
            role_scope=role_scope,
            filters_applied=filters,
        ),
        summary=summary,
        agents=agents,
        router=router,
        retrieval=retrieval,
        answer=answer,
        citation=citation,
        quality=quality,
        methodologists=methodologists,
        knowledge=knowledge,
        documents=documents,
        feedback=feedback_analytics,
        problem_topics=problem_topics,
        timeseries=timeseries,
    )
