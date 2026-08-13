from fastapi import APIRouter, Request

from backend.schemas.models import FeedbackRequest, FeedbackResponse

router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
async def feedback(payload: FeedbackRequest, request: Request):
    agent = request.app.state.agent
    preferences_used = [p.dict() for p in payload.preferences_used]
    result = agent.handle_feedback(
        action=payload.action,
        preferences_used=preferences_used,
        edited_text=payload.edited_text,
        free_text=payload.free_text,
    )
    return result
