from fastapi import APIRouter, status

from app.feedback.models import FeedbackCreate, FeedbackPublic
from app.feedback.service import feedback_service

router = APIRouter(prefix="/explain-feedback", tags=["Explain Feedback"])


@router.post("", response_model=FeedbackPublic, status_code=status.HTTP_201_CREATED)
async def create_feedback(req: FeedbackCreate) -> FeedbackPublic:
    return feedback_service.create(req)
