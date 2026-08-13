"""
Problem Generator.

Rather than blindly assuming preferences, this component identifies
categories where the developer profile is still uncertain and generates a
clarifying question to actively elicit a learning signal -- classic
exploration vs. exploitation in an agent that learns online.
"""

from typing import Optional

from backend.agent.preference_extractor import PreferenceExtractor
from backend.memory.profile_manager import ProfileManager

QUESTION_TEMPLATES = {
    "frameworks": "Would you prefer a specific framework (e.g. FastAPI vs Flask) for this?",
    "testing": "Would you prefer pytest or unittest for this project?",
    "databases": "Any preference on the database (PostgreSQL, MongoDB, SQLite...)?",
    "validation": "Should I use a validation library like Pydantic, or keep it plain?",
    "style": "Do you want async endpoints, or is synchronous fine?",
    "architecture": "Should this follow REST, microservices, or another architecture style?",
}

# Only ask about categories that are actually relevant to "coding request"
# style prompts -- languages are usually obvious from context.
ASKABLE_CATEGORIES = ["frameworks", "testing", "databases", "validation", "style"]


class ProblemGenerator:
    def __init__(self, profile_manager: Optional[ProfileManager] = None):
        self.profile_manager = profile_manager or ProfileManager()

    def maybe_generate_question(self, threshold: float = 0.65) -> Optional[dict]:
        """
        Returns at most one clarifying question dict {category, question},
        or None if the profile is confident enough everywhere we care about.
        """
        uncertain = self.profile_manager.get_uncertain_categories(
            known_categories=ASKABLE_CATEGORIES, threshold=threshold
        )
        if not uncertain:
            return None

        category = uncertain[0]
        question = QUESTION_TEMPLATES.get(category, f"What's your preference for {category}?")
        self.profile_manager.mark_asked(category)
        return {"category": category, "question": question}
