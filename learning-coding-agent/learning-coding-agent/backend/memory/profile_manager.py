"""
ProfileManager owns all reads/writes to the persistent developer profile.

This is where the actual confidence-based learning math lives:

    new_confidence = old_confidence * (1 - lr) + feedback_value * lr

`lr` (learning rate) is higher for explicit feedback than for inferred
feedback, since an explicit statement ("I prefer FastAPI") is a much
stronger signal than an implicit one (the developer just happened to pick
FastAPI this one time).
"""

from datetime import datetime, timedelta
from typing import Optional

from backend.memory.database import get_session
from backend.memory.models import PreferenceRecord, LearningEvent, OpenQuestion

DEFAULT_CONFIDENCE = 0.5

# Learning rates by feedback source. Tunable, but kept explainable/simple
# per the spec -- no black-box weighting.
LEARNING_RATES = {
    "explicit": 0.35,
    "inferred": 0.15,
}


class ProfileManager:
    def __init__(self, learning_rates: Optional[dict] = None):
        self.learning_rates = learning_rates or LEARNING_RATES

    # ------------------------------------------------------------------
    # Core learning update
    # ------------------------------------------------------------------
    def update_preference(
        self,
        category: str,
        value: str,
        sentiment: str,
        feedback_type: str = "explicit",
        source_text: Optional[str] = None,
        explicit_confidence: Optional[float] = None,
    ) -> dict:
        """
        Apply one piece of feedback about (category, value) to the profile.

        sentiment: "positive" or "negative"
        feedback_type: "explicit" or "inferred" -- controls the learning rate
        explicit_confidence: if the extractor already estimated how sure it
            is about this signal (0-1), we blend it into the feedback_value
            instead of using a flat 1.0/0.0, so a hedgy statement moves the
            needle less than a confident one.
        """
        feedback_strength = explicit_confidence if explicit_confidence is not None else 0.9
        feedback_value = feedback_strength if sentiment == "positive" else (1 - feedback_strength)
        lr = self.learning_rates.get(feedback_type, 0.15)

        with get_session() as session:
            record = (
                session.query(PreferenceRecord)
                .filter_by(category=category, value=value)
                .one_or_none()
            )
            if record is None:
                old_confidence = DEFAULT_CONFIDENCE
                record = PreferenceRecord(
                    category=category,
                    value=value,
                    confidence=old_confidence,
                    observations=0,
                )
                session.add(record)
                session.flush()
            else:
                old_confidence = record.confidence

            new_confidence = old_confidence * (1 - lr) + feedback_value * lr
            new_confidence = max(0.01, min(0.99, new_confidence))

            record.confidence = new_confidence
            record.observations += 1
            record.last_updated = datetime.utcnow()

            event = LearningEvent(
                category=category,
                value=value,
                old_confidence=old_confidence,
                new_confidence=new_confidence,
                feedback_type=feedback_type,
                source_text=source_text,
            )
            session.add(event)

            # Mark any open question about this category as resolved once we
            # get a confident enough signal.
            if new_confidence > 0.75 or new_confidence < 0.25:
                oq = session.query(OpenQuestion).filter_by(category=category).one_or_none()
                if oq:
                    oq.resolved = True

            return {
                "category": category,
                "value": value,
                "old_confidence": round(old_confidence, 4),
                "new_confidence": round(new_confidence, 4),
                "feedback_type": feedback_type,
            }

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def get_full_profile(self) -> dict:
        with get_session() as session:
            records = session.query(PreferenceRecord).all()
            profile: dict = {}
            for r in records:
                profile.setdefault(r.category, {})[r.value] = round(r.confidence, 4)
            return profile

    def get_top_preferences(self, min_confidence: float = 0.6, per_category: int = 1) -> dict:
        """Return the single most-confident value per category, above threshold.
        This is what gets injected into the LLM context."""
        with get_session() as session:
            records = session.query(PreferenceRecord).all()
            by_category: dict = {}
            for r in records:
                by_category.setdefault(r.category, []).append(r)

            result = {}
            for category, recs in by_category.items():
                recs.sort(key=lambda r: r.confidence, reverse=True)
                top = recs[:per_category]
                top = [r for r in top if r.confidence >= min_confidence]
                if top:
                    result[category] = [
                        {"value": r.value, "confidence": round(r.confidence, 4), "observations": r.observations}
                        for r in top
                    ]
            return result

    def get_confidence(self, category: str, value: str) -> float:
        with get_session() as session:
            record = (
                session.query(PreferenceRecord)
                .filter_by(category=category, value=value)
                .one_or_none()
            )
            return record.confidence if record else DEFAULT_CONFIDENCE

    def get_uncertain_categories(self, known_categories: list, threshold: float = 0.65) -> list:
        """Categories where we have no record above `threshold` confidence --
        candidates for the Problem Generator to ask about."""
        with get_session() as session:
            uncertain = []
            for category in known_categories:
                best = (
                    session.query(PreferenceRecord)
                    .filter_by(category=category)
                    .order_by(PreferenceRecord.confidence.desc())
                    .first()
                )
                if best is None or best.confidence < threshold:
                    already_asked = (
                        session.query(OpenQuestion)
                        .filter_by(category=category, resolved=False)
                        .filter(OpenQuestion.asked_at > datetime.utcnow() - timedelta(hours=1))
                        .one_or_none()
                    )
                    if not already_asked:
                        uncertain.append(category)
            return uncertain

    def mark_asked(self, category: str):
        with get_session() as session:
            oq = session.query(OpenQuestion).filter_by(category=category).one_or_none()
            if oq:
                oq.asked_at = datetime.utcnow()
                oq.resolved = False
            else:
                session.add(OpenQuestion(category=category))

    def get_learning_history(self, limit: int = 100) -> list:
        with get_session() as session:
            events = (
                session.query(LearningEvent)
                .order_by(LearningEvent.timestamp.desc())
                .limit(limit)
                .all()
            )
            return [e.to_dict() for e in events]

    def explain(self, category: str) -> Optional[dict]:
        """Explainability: why does the agent believe what it believes about `category`?"""
        with get_session() as session:
            top = (
                session.query(PreferenceRecord)
                .filter_by(category=category)
                .order_by(PreferenceRecord.confidence.desc())
                .first()
            )
            if not top:
                return None
            explicit_events = (
                session.query(LearningEvent)
                .filter_by(category=category, value=top.value, feedback_type="explicit")
                .count()
            )
            return {
                "category": category,
                "value": top.value,
                "confidence": round(top.confidence, 4),
                "observations": top.observations,
                "explicit_signals": explicit_events,
            }
