import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from app.agents.answer.schemas import AnswerAgentOutput
from app.agents.router.schemas import RouterAgentOutput
from app.core.paths import get_data_dir
from app.storage.json_store import file_lock, read_json, write_json
from app.tasks.models import MethodologistAnswer

if TYPE_CHECKING:
    from app.agents.quality.schemas import QualityAgentOutput


def _questions_path():
    return get_data_dir() / "questions.json"


def _load_questions() -> list[dict[str, Any]]:
    raw = read_json(_questions_path())
    return raw if isinstance(raw, list) else []


def _save_questions(questions: list[dict[str, Any]]) -> None:
    write_json(_questions_path(), questions)


def save_routing_to_question(
    question_id: str,
    output: RouterAgentOutput,
    *,
    user_id: str,
) -> dict[str, Any]:
    with file_lock(_questions_path()):
        questions = _load_questions()
        question = next((q for q in questions if q.get("id") == question_id), None)
        if question is None:
            question = {
                "id": question_id,
                "user_id": user_id,
                "question": "",
                "created_at": datetime.now(UTC).isoformat(),
            }
            questions.append(question)

        question.update(
            {
                "insurance_type": output.insurance_type,
                "topic": output.topic,
                "route": output.route.value,
                "methodologist_group": output.methodologist_group,
                "routing_confidence": output.routing_confidence.value,
                "routed_at": datetime.now(UTC).isoformat(),
            }
        )
        _save_questions(questions)
        return question


def save_answer_to_question(
    question_id: str,
    output: AnswerAgentOutput,
    *,
    answer_run_id: str,
    user_id: str,
) -> dict[str, Any]:
    with file_lock(_questions_path()):
        questions = _load_questions()
        question = next((q for q in questions if q.get("id") == question_id), None)
        if question is None:
            question = {
                "id": question_id,
                "user_id": user_id,
                "question": "",
                "created_at": datetime.now(UTC).isoformat(),
            }
            questions.append(question)

        question.update(
            {
                "answer": output.answer,
                "short_answer": output.short_answer,
                "answer_status": output.status.value,
                "citations": [c.model_dump(mode="json") for c in output.citations],
                "used_source_ids": output.used_source_ids,
                "needs_methodologist": output.needs_methodologist,
                "answer_run_id": answer_run_id,
                "answered_at": datetime.now(UTC).isoformat(),
            }
        )
        _save_questions(questions)
        return question


def upsert_question_from_pipeline(
    *,
    question_id: str,
    user_id: str,
    question: str = "",
    router_result: RouterAgentOutput | None = None,
    answer_result: AnswerAgentOutput | None = None,
    quality_result: "QualityAgentOutput | None" = None,
    clarification_question: str | None = None,
    task_status: str | None = None,
    task_id: str | None = None,
    runtime_run_id: str | None = None,
) -> dict[str, Any]:
    if not question_id:
        return {}
    with file_lock(_questions_path()):
        questions = _load_questions()
        record = next((q for q in questions if q.get("id") == question_id), None)
        if record is None:
            record = {
                "id": question_id,
                "user_id": user_id,
                "question": question,
                "created_at": datetime.now(UTC).isoformat(),
            }
            questions.append(record)

        if question:
            record["question"] = question
        if router_result:
            record.update(
                {
                    "insurance_type": router_result.insurance_type,
                    "topic": router_result.topic,
                    "route": router_result.route.value,
                    "methodologist_group": router_result.methodologist_group,
                    "routing_confidence": router_result.routing_confidence.value,
                    "routed_at": datetime.now(UTC).isoformat(),
                }
            )
        if answer_result:
            record.update(
                {
                    "answer": answer_result.answer,
                    "short_answer": answer_result.short_answer,
                    "answer_status": answer_result.status.value,
                }
            )
        if quality_result:
            record.update(
                {
                    "quality_decision": quality_result.decision.value,
                    "quality_status": quality_result.quality_status.value,
                    "escalated_at": datetime.now(UTC).isoformat(),
                }
            )
        if clarification_question:
            record["clarification_question"] = clarification_question
        if task_status:
            record["task_status"] = task_status
        if task_id:
            record["task_id"] = task_id
        if runtime_run_id:
            record["runtime_run_id"] = runtime_run_id
        record["updated_at"] = datetime.now(UTC).isoformat()
        _save_questions(questions)
        return record


def save_methodologist_answer_to_question(
    *,
    question_id: str,
    task_id: str,
    answer: MethodologistAnswer,
    methodologist_id: str,
) -> dict[str, Any]:
    with file_lock(_questions_path()):
        questions = _load_questions()
        record = next((q for q in questions if q.get("id") == question_id), None)
        if record is None:
            raise ValueError(f"Question {question_id} not found")

        now = datetime.now(UTC).isoformat()
        record.update(
            {
                "final_answer": answer.answer,
                "final_short_answer": answer.short_answer,
                "final_answer_type": "methodologist",
                "final_answered_by": methodologist_id,
                "final_answered_at": now,
                "final_sources": [s.model_dump(mode="json") for s in answer.sources],
                "task_id": task_id,
                "task_status": "answered",
                "updated_at": now,
            }
        )
        _save_questions(questions)
        return record


def get_question_by_id(question_id: str) -> dict[str, Any] | None:
    return next((q for q in _load_questions() if q.get("id") == question_id), None)


def get_questions_for_user(user_id: str) -> list[dict[str, Any]]:
    return [q for q in _load_questions() if q.get("user_id") == user_id]


def create_question_id() -> str:
    return f"q_{uuid.uuid4().hex[:12]}"
