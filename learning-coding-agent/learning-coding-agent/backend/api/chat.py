from fastapi import APIRouter, Request

from backend.schemas.models import ChatRequest, ChatResponse

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request):
    agent = request.app.state.agent
    result = await agent.handle_chat(payload.message)
    return {
        "response": result["response"],
        "learned_preferences_used": [p["value"] for p in result["preferences_used"]],
        "preferences_used": result["preferences_used"],
        "learning_updates": result["learning_updates"],
        "clarifying_question": result["clarifying_question"],
    }
