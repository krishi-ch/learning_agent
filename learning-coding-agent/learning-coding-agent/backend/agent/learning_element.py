"""
Learning Element.

Takes a CriticVerdict (structured feedback signals) and applies it to the
persistent developer profile via ProfileManager's confidence-based update
rule. This is the only component allowed to write preference updates.
"""

from typing import List

from backend.agent.critic import CriticVerdict
from backend.memory.profile_manager import ProfileManager


class LearningElement:
    def __init__(self, profile_manager: ProfileManager = None):
        self.profile_manager = profile_manager or ProfileManager()

    def apply(self, verdict: CriticVerdict, source_text: str = None) -> List[dict]:
        updates = []
        for signal in verdict.signals:
            result = self.profile_manager.update_preference(
                category=signal.category,
                value=signal.value,
                sentiment=signal.sentiment,
                feedback_type=verdict.feedback_type,
                source_text=source_text or signal.matched_text,
                explicit_confidence=signal.confidence,
            )
            updates.append(result)
        return updates
