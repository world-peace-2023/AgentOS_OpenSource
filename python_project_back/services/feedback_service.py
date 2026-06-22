"""Feedback loop service."""
from typing import Any, Dict

from sqlalchemy.orm import Session

from db_models.db_models import Feedback
from db_models.schemas import FeedbackCreateRequest
from services.audit_service import AuditService


class FeedbackService:
    """Create and list answer feedback."""

    @staticmethod
    def create_feedback(db: Session, user_id: int, req: FeedbackCreateRequest) -> Dict[str, Any]:
        feedback = Feedback(
            user_id=user_id,
            conversation_id=req.conversation_id,
            message_id=req.message_id,
            run_id=req.run_id,
            rating=req.rating,
            correct_intent=req.correct_intent,
            corrected_answer=req.corrected_answer,
            reason=req.reason,
            feedback_metadata={},
        )
        db.add(feedback)
        db.commit()
        db.refresh(feedback)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="feedback",
            resource_id=feedback.id,
            action="feedback.create",
            metadata={
                "conversation_id": req.conversation_id,
                "run_id": req.run_id,
                "rating": req.rating,
                "correct_intent": req.correct_intent,
            },
        )
        return FeedbackService.to_dict(feedback)

    @staticmethod
    def to_dict(feedback: Feedback) -> Dict[str, Any]:
        return {
            "id": feedback.id,
            "conversation_id": feedback.conversation_id,
            "message_id": feedback.message_id,
            "run_id": feedback.run_id,
            "rating": feedback.rating,
            "correct_intent": feedback.correct_intent,
            "corrected_answer": feedback.corrected_answer,
            "reason": feedback.reason,
            "created_at": feedback.created_at.isoformat() if feedback.created_at else None,
        }
