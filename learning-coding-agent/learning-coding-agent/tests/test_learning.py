import os
import tempfile

import pytest


@pytest.fixture
def profile_manager(monkeypatch):
    """Fresh, isolated SQLite DB per test so tests don't interfere."""
    tmp_dir = tempfile.mkdtemp()
    db_path = os.path.join(tmp_dir, "test.db")
    monkeypatch.setenv("AGENT_DB_PATH", db_path)

    # Reimport fresh modules bound to the new DB path.
    import importlib
    import backend.memory.database as database_module
    importlib.reload(database_module)
    database_module.init_db()

    from backend.memory.profile_manager import ProfileManager
    return ProfileManager()


def test_initial_confidence_is_default(profile_manager):
    assert profile_manager.get_confidence("frameworks", "FastAPI") == 0.5


def test_explicit_preference_increases_confidence(profile_manager):
    result = profile_manager.update_preference(
        category="frameworks", value="FastAPI", sentiment="positive",
        feedback_type="explicit", explicit_confidence=0.95,
    )
    assert result["new_confidence"] > result["old_confidence"]
    assert result["new_confidence"] > 0.5


def test_confidence_increases_with_repeated_positive_feedback(profile_manager):
    confidences = []
    for _ in range(4):
        r = profile_manager.update_preference(
            category="frameworks", value="FastAPI", sentiment="positive",
            feedback_type="explicit", explicit_confidence=0.9,
        )
        confidences.append(r["new_confidence"])
    # monotonically increasing (approaching the feedback value asymptotically)
    assert confidences == sorted(confidences)
    assert confidences[-1] > confidences[0]


def test_rejection_decreases_confidence_and_alternative_rises(profile_manager):
    # Build up FastAPI confidence first
    for _ in range(4):
        profile_manager.update_preference(
            category="frameworks", value="FastAPI", sentiment="positive",
            feedback_type="explicit", explicit_confidence=0.9,
        )
    high = profile_manager.get_confidence("frameworks", "FastAPI")
    assert high > 0.8

    # Now repeatedly reject FastAPI / prefer Flask
    for _ in range(4):
        profile_manager.update_preference(
            category="frameworks", value="FastAPI", sentiment="negative",
            feedback_type="explicit", explicit_confidence=0.9,
        )
        profile_manager.update_preference(
            category="frameworks", value="Flask", sentiment="positive",
            feedback_type="explicit", explicit_confidence=0.9,
        )

    lowered = profile_manager.get_confidence("frameworks", "FastAPI")
    flask_conf = profile_manager.get_confidence("frameworks", "Flask")
    assert lowered < high
    assert flask_conf > 0.5


def test_new_request_uses_learned_preference_in_context(profile_manager):
    for _ in range(3):
        profile_manager.update_preference(
            category="frameworks", value="FastAPI", sentiment="positive",
            feedback_type="explicit", explicit_confidence=0.9,
        )
    top = profile_manager.get_top_preferences(min_confidence=0.6)
    assert "frameworks" in top
    assert top["frameworks"][0]["value"] == "FastAPI"


def test_learning_history_is_recorded(profile_manager):
    profile_manager.update_preference(
        category="frameworks", value="FastAPI", sentiment="positive",
        feedback_type="explicit", explicit_confidence=0.9,
    )
    history = profile_manager.get_learning_history()
    assert len(history) == 1
    assert history[0]["category"] == "frameworks"
    assert history[0]["value"] == "FastAPI"


def test_profile_persists_across_manager_instances(profile_manager):
    """Simulates an application restart: a brand-new ProfileManager instance
    reading from the same SQLite file should see prior learning."""
    profile_manager.update_preference(
        category="frameworks", value="FastAPI", sentiment="positive",
        feedback_type="explicit", explicit_confidence=0.9,
    )
    from backend.memory.profile_manager import ProfileManager
    new_instance = ProfileManager()
    assert new_instance.get_confidence("frameworks", "FastAPI") > 0.5
