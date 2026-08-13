from fastapi import APIRouter, Request, HTTPException

from backend.memory.database import reset_db

router = APIRouter()


@router.get("/profile")
async def get_profile(request: Request):
    agent = request.app.state.agent
    return agent.get_profile()


@router.get("/learning-history")
async def get_history(request: Request, limit: int = 100):
    agent = request.app.state.agent
    return agent.get_history(limit=limit)


@router.get("/explain/{category}")
async def explain(category: str, request: Request):
    agent = request.app.state.agent
    result = agent.explain(category)
    if not result:
        raise HTTPException(status_code=404, detail=f"No learned data yet for category '{category}'")
    return result


@router.post("/profile/reset")
async def reset_profile():
    reset_db()
    return {"status": "reset"}


@router.get("/health")
async def health(request: Request):
    agent = request.app.state.agent
    return {
        "status": "ok",
        "llm_provider": type(agent.performance.llm).__name__,
        "llm_available": agent.performance.llm.is_available(),
    }
