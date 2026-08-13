"""
Critic.

Evaluates the outcome of an interaction (accept / reject / edit / free-text
reply) and converts it into structured feedback events that the Learning
Element can apply to the profile.

Distinguishes:
  - explicit feedback: developer directly says what they want ("use FastAPI")
    or clicks Accept/Reject on a specific generation.
  - inferred feedback: pattern noticed over several turns, e.g. the same
    framework requested 3 times in a row without being told to.
"""

from dataclasses import dataclass
from typing import List, Optional

from backend.agent.preference_extractor import PreferenceExtractor, PreferenceSignal


@dataclass
class CriticVerdict:
    feedback_type: str          # "explicit" | "inferred"
    signals: List[PreferenceSignal]
    reason: str


class Critic:
    def __init__(self):
        self.extractor = PreferenceExtractor()

    def evaluate_text_feedback(self, feedback_text: str) -> CriticVerdict:
        """Evaluate free-text developer feedback, e.g. a chat reply."""
        signals = self.extractor.extract(feedback_text)
        return CriticVerdict(
            feedback_type="explicit",
            signals=signals,
            reason="Developer provided direct natural-language feedback.",
        )

    def evaluate_button_feedback(
        self,
        action: str,
        preferences_used: List[dict],
        edited_text: Optional[str] = None,
    ) -> CriticVerdict:
        """
        Evaluate structured UI feedback: accept / reject / edit.

        preferences_used: the list of {category, value} the Performance
            Element actually injected into the generation that's being
            reviewed -- accepting/rejecting reinforces/weakens exactly those.
        """
        signals: List[PreferenceSignal] = []

        if action == "accept":
            for p in preferences_used:
                signals.append(PreferenceSignal(
                    category=p["category"], value=p["value"],
                    sentiment="positive", confidence=0.85,
                    matched_text="[accepted generation]",
                ))
            reason = "Developer explicitly accepted the generated solution."

        elif action == "reject":
            for p in preferences_used:
                signals.append(PreferenceSignal(
                    category=p["category"], value=p["value"],
                    sentiment="negative", confidence=0.75,
                    matched_text="[rejected generation]",
                ))
            reason = "Developer explicitly rejected the generated solution."

        elif action == "edit" and edited_text:
            # Extract new signals directly from what the developer typed in
            # their edit -- this is where manual code changes reveal intent.
            signals = self.extractor.extract(edited_text)
            reason = "Developer manually modified the generated code/response."

        else:
            reason = "No actionable signal in this feedback."

        return CriticVerdict(feedback_type="explicit", signals=signals, reason=reason)

    def detect_implicit_pattern(self, recent_values: List[str], category: str, min_repeats: int = 3) -> Optional[PreferenceSignal]:
        """
        Look at the last N requested values for a category (e.g. last 3
        frameworks requested) and, if they all agree, emit an inferred
        preference signal even though the developer never said it outright.
        """
        if len(recent_values) < min_repeats:
            return None
        last_n = recent_values[-min_repeats:]
        if len(set(last_n)) == 1:
            return PreferenceSignal(
                category=category,
                value=last_n[0],
                sentiment="positive",
                confidence=0.6,
                matched_text=f"[repeated {min_repeats}x without explicit statement]",
            )
        return None
