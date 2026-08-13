"""
Performance Element.

Given a coding request, retrieves the relevant learned preferences and
constructs the prompt actually sent to the LLM -- this is "context
injection" (spec section 10). It never touches feedback; that's the
Learning Element's job.
"""

from backend.llm.base import LLMProvider
from backend.memory.profile_manager import ProfileManager

SYSTEM_PROMPT = (
    "You are a coding assistant. Generate concise, correct code for the "
    "developer's request. When the developer's learned preferences are "
    "provided, use them -- do not ask for information you already have. "
    "Briefly state which preferences you applied."
)

CATEGORY_LABELS = {
    "frameworks": "Framework",
    "languages": "Language",
    "databases": "Database",
    "validation": "Validation",
    "style": "Style",
    "architecture": "Architecture",
    "testing": "Testing",
}


class PerformanceElement:
    def __init__(self, llm: LLMProvider, profile_manager: ProfileManager = None):
        self.llm = llm
        self.profile_manager = profile_manager or ProfileManager()

    def build_prompt(self, task: str, min_confidence: float = 0.6) -> tuple[str, list]:
        top_prefs = self.profile_manager.get_top_preferences(min_confidence=min_confidence)

        lines = [f"Current task:\n{task}\n"]
        preferences_used = []

        if top_prefs:
            lines.append("Relevant learned developer preferences:")
            for category, entries in top_prefs.items():
                label = CATEGORY_LABELS.get(category, category.title())
                for entry in entries:
                    lines.append(f"{label}: {entry['value']} (confidence: {entry['confidence']})")
                    preferences_used.append({"category": category, "value": entry["value"], "confidence": entry["confidence"]})
        else:
            lines.append("No confident learned preferences yet -- use sensible defaults "
                          "and note that the developer hasn't stated any preferences.")

        return "\n".join(lines), preferences_used

    async def generate(self, task: str) -> dict:
        prompt, preferences_used = self.build_prompt(task)
        response_text = await self.llm.complete(SYSTEM_PROMPT, prompt)
        return {
            "response": response_text,
            "preferences_used": preferences_used,
            "prompt_sent": prompt,
        }
