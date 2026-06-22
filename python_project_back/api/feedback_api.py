"""Feedback API."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from db_models.schemas import FeedbackCreateRequest
from services.feedback_service import FeedbackService
from utils.db import get_db

router = APIRouter(prefix="/feedback", tags=["反馈闭环"])


@router.post("", summary="提交回答反馈")
def create_feedback(
    req: FeedbackCreateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    result = FeedbackService.create_feedback(db, current_user_id, req)
    return success(data=result, msg="反馈已提交")
