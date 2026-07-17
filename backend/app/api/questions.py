from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, require_any_role, require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.services.question_service import get_question_by_id, get_questions_for_user
from app.tasks.exceptions import TaskAccessDeniedError, TaskError, TaskNotFoundError
from app.tasks.service import TaskService, get_task_service

router = APIRouter(prefix="/questions")

EmployeeAccess = Annotated[User, Depends(require_role(UserRole.EMPLOYEE))]
QuestionAccess = Annotated[
    User,
    Depends(require_any_role(UserRole.EMPLOYEE, UserRole.METHODOLOGIST, UserRole.ADMIN)),
]


def _can_view_question(user: User, question: dict[str, Any], task_service: TaskService) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.EMPLOYEE:
        return question.get("user_id") == user.id
    if user.role == UserRole.METHODOLOGIST:
        task_id = question.get("task_id")
        if task_id:
            try:
                task_service.get_task(user, task_id)
                return True
            except TaskError:
                return False
    return False


@router.get("/my")
def my_questions(
    current_user: EmployeeAccess,
) -> list[dict[str, Any]]:
    return sorted(
        get_questions_for_user(current_user.id),
        key=lambda q: q.get("created_at", ""),
        reverse=True,
    )


@router.get("/{question_id}")
def get_question(
    question_id: str,
    current_user: QuestionAccess,
    task_service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    question = get_question_by_id(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Вопрос не найден")
    if not _can_view_question(current_user, question, task_service):
        raise HTTPException(status_code=403, detail="Нет доступа к вопросу")
    return question


@router.get("/{question_id}/final-answer")
def get_final_answer(
    question_id: str,
    current_user: QuestionAccess,
    task_service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    question = get_question_by_id(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Вопрос не найден")
    if not _can_view_question(current_user, question, task_service):
        raise HTTPException(status_code=403, detail="Нет доступа")

    if question.get("final_answer"):
        return {
            "source": "methodologist",
            "answer": question.get("final_answer"),
            "short_answer": question.get("final_short_answer"),
            "sources": question.get("final_sources", []),
            "answered_by": question.get("final_answered_by"),
            "answered_at": question.get("final_answered_at"),
            "task_id": question.get("task_id"),
        }
    if question.get("answer"):
        return {
            "source": "ai",
            "answer": question.get("answer"),
            "short_answer": question.get("short_answer"),
            "sources": question.get("citations", []),
            "answered_at": question.get("answered_at"),
        }
    return {"source": None, "answer": None, "short_answer": None, "sources": []}
