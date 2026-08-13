import os
import tempfile
import importlib

import pytest


@pytest.fixture
def agent(monkeypatch):
    tmp_dir = tempfile.mkdtemp()
    db_path = os.path.join(tmp_dir, "test.db")
    monkeypatch.setenv("AGENT_DB_PATH", db_path)

    import backend.memory.database as database_module
    importlib.reload(database_module)
    database_module.init_db()

    from backend.agent.learning_agent import LearningAgent
    from backend.llm.mock import MockProvider

    return LearningAgent(MockProvider())


@pytest.mark.asyncio
async def test_fresh_agent_has_no_preferences_used(agent):
    result = await agent.handle_chat("Create a REST API.")
    assert result["preferences_used"] == []


@pytest.mark.asyncio
async def test_agent_learns_from_explicit_statement_in_request(agent):
    await agent.handle_chat("I prefer FastAPI. Always use Pydantic and async endpoints.")
    profile = agent.get_profile()
    assert profile["frameworks"]["FastAPI"] > 0.5
    assert profile["validation"]["Pydantic"] > 0.5
    assert profile["style"]["async"] > 0.5


@pytest.mark.asyncio
async def test_agent_uses_learned_preference_on_next_request(agent):
    await agent.handle_chat("I prefer FastAPI. Always use Pydantic and async endpoints.")
    await agent.handle_chat("I prefer FastAPI. Always use Pydantic and async endpoints.")
    result = await agent.handle_chat("Create an authentication API.")
    used_values = [p["value"] for p in result["preferences_used"]]
    assert "FastAPI" in used_values


@pytest.mark.asyncio
async def test_agent_adapts_when_preference_changes(agent):
    for _ in range(3):
        await agent.handle_chat("I prefer FastAPI.")
    profile = agent.get_profile()
    fastapi_before = profile["frameworks"]["FastAPI"]

    for _ in range(3):
        await agent.handle_chat("Actually, use Flask instead of FastAPI for this project.")

    profile_after = agent.get_profile()
    assert profile_after["frameworks"]["FastAPI"] < fastapi_before
    assert profile_after["frameworks"]["Flask"] > 0.5


def test_explain_returns_none_when_no_data(agent):
    assert agent.explain("frameworks") is None


@pytest.mark.asyncio
async def test_explain_returns_reasoning_after_learning(agent):
    for _ in range(3):
        await agent.handle_chat("I prefer FastAPI.")
    explanation = agent.explain("frameworks")
    assert explanation["value"] == "FastAPI"
    assert explanation["explicit_signals"] >= 1


@pytest.mark.asyncio
async def test_button_feedback_updates_profile(agent):
    result = await agent.handle_chat("Create a REST API.")
    # simulate rejecting a generation that used no preferences yet, then
    # accepting one that explicitly used FastAPI
    agent.handle_feedback(
        action="accept",
        preferences_used=[{"category": "frameworks", "value": "FastAPI", "confidence": 0.8}],
    )
    profile = agent.get_profile()
    assert profile["frameworks"]["FastAPI"] > 0.5
