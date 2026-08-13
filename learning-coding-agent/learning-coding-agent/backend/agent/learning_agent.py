"""
LearningAgent -- orchestrates the full learning loop:

    Request -> Performance Element (+ learned profile) -> LLM -> Response
             -> Developer Feedback -> Critic -> Learning Element
             -> Updated Memory -> better Future Responses

This is the class the API layer talks to.
"""

from collections import defaultdict
from typing import Optional

from backend.agent.performance_element import PerformanceElement
from backend.agent.learning_element import LearningElement
from backend.agent.critic import Critic
from backend.agent.problem_generator import ProblemGenerator
from backend.llm.base import LLMProvider
from backend.memory.profile_manager import ProfileManager


class LearningAgent:
    def __init__(self, llm: LLMProvider):
        self.profile_manager = ProfileManager()
        self.performance = PerformanceElement(llm, self.profile_manager)
        self.learning = LearningElement(self.profile_manager)
        self.critic = Critic()
        self.problem_generator = ProblemGenerator(self.profile_manager)
        # in-memory recent-request tracker per category, for implicit
        # pattern detection (recent process history, not persisted -- the
        # persisted signal is the resulting LearningEvent once detected)
        self._recent_by_category: dict = defaultdict(list)

    async def handle_chat(self, message: str) -> dict:
        """Full turn: extract any preferences stated in the request itself,
        generate a response using current profile, and possibly append a
        clarifying question from the Problem Generator."""

        # A request can itself contain explicit preference statements
        # ("Build this with FastAPI"), so run it through the critic too.
        verdict = self.critic.evaluate_text_feedback(message)
        learning_updates = self.learning.apply(verdict, source_text=message) if verdict.signals else []

        # track for implicit pattern detection
        for signal in verdict.signals:
            self._recent_by_category[signal.category].append(signal.value)

        result = await self.performance.generate(message)

        question = self.problem_generator.maybe_generate_question()

        return {
            "response": result["response"],
            "preferences_used": result["preferences_used"],
            "learning_updates": learning_updates,
            "clarifying_question": question,
        }

    def handle_feedback(
        self,
        action: str,
        preferences_used: list,
        edited_text: Optional[str] = None,
        free_text: Optional[str] = None,
    ) -> dict:
        """Explicit feedback path: accept/reject/edit buttons, or a free-text
        follow-up like 'use FastAPI instead'."""
        updates = []

        if free_text:
            verdict = self.critic.evaluate_text_feedback(free_text)
            updates += self.learning.apply(verdict, source_text=free_text)

        if action:
            verdict = self.critic.evaluate_button_feedback(action, preferences_used, edited_text)
            updates += self.learning.apply(verdict, source_text=edited_text or f"[{action}]")

        return {"updates": updates}

    def explain(self, category: str) -> Optional[dict]:
        return self.profile_manager.explain(category)

    def get_profile(self) -> dict:
        return self.profile_manager.get_full_profile()

    def get_history(self, limit: int = 100) -> list:
        return self.profile_manager.get_learning_history(limit=limit)
