from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.dashboard.exceptions import FeedbackAccessDeniedError, FeedbackNotAllowedError
from app.dashboard.schemas import FeedbackCreateRequest, FeedbackRecord
from app.dashboard.service import FeedbackService, get_feedback_service

router = APIRouter(prefix="/feedback")

EmployeeUser = Annotated[User, Depends(require_role(UserRole.EMPLOYEE))]


@router.post("", response_model=FeedbackRecord, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    request: FeedbackCreateRequest,
    current_user: EmployeeUser,
    service: FeedbackService = Depends(get_feedback_service),
) -> FeedbackRecord:
    try:
        record = service.submit(current_user, request)
        return FeedbackRecord.model_validate(record)
    except FeedbackAccessDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except FeedbackNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
