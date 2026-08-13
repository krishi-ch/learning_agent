"""
Preference Extractor.

Turns natural-language developer feedback into structured preference
signals: {category, value, sentiment, confidence}.

This component IS rule/keyword-based (a lexicon + negation-aware regex),
which the spec explicitly allows for deterministic sub-components. The
important distinction from a "fake learning" chatbot is that this is only
the *signal extraction* step -- what happens next (confidence-weighted
updates, persistence, history, context injection, adaptation over time)
is genuine state that accumulates across turns. See profile_manager.py
and learning_element.py.
"""

import re
from dataclasses import dataclass
from typing import List

# category -> list of (value, [aliases/regex fragments])
LEXICON = {
    "languages": {
        "Python": [r"python"],
        "JavaScript": [r"javascript", r"\bjs\b"],
        "TypeScript": [r"typescript", r"\bts\b"],
        "Java": [r"\bjava\b(?!script)"],
        "Go": [r"\bgolang\b", r"\bgo\b"],
    },
    "frameworks": {
        "FastAPI": [r"fastapi"],
        "Flask": [r"\bflask\b"],
        "Django": [r"\bdjango\b"],
        "Express": [r"\bexpress(\.js)?\b"],
        "React": [r"\breact\b"],
        "Node.js": [r"node\.?js"],
    },
    "databases": {
        "PostgreSQL": [r"postgres(ql)?"],
        "MongoDB": [r"mongo(db)?"],
        "MySQL": [r"mysql"],
        "SQLite": [r"sqlite"],
        "Redis": [r"redis"],
    },
    "validation": {
        "Pydantic": [r"pydantic"],
        "Marshmallow": [r"marshmallow"],
        "Zod": [r"\bzod\b"],
    },
    "style": {
        "async": [r"\basync\b", r"asynchronous"],
        "sync": [r"\bsync\b(?!hronous)", r"\bsynchronous\b"],
        "type_hints": [r"type hints?", r"type[- ]annotat"],
        "docstrings": [r"docstrings?"],
        "functional": [r"functional programming", r"\bfp\b"],
        "oop": [r"\boop\b", r"object[- ]oriented"],
    },
    "architecture": {
        "REST": [r"\brest(ful)?\b"],
        "microservices": [r"microservices?"],
        "monolithic": [r"monolith(ic)?"],
        "MVC": [r"\bmvc\b"],
        "clean_architecture": [r"clean architecture"],
        "RAG": [r"\brag\b"],
        "agentic": [r"agentic"],
    },
    "testing": {
        "pytest": [r"pytest"],
        "unittest": [r"unittest"],
        "integration_testing": [r"integration test"],
        "unit_testing": [r"unit test"],
    },
}

NEGATION_WORDS = [
    "don't", "do not", "dont", "stop using", "avoid", "never use",
    "not", "no more", "instead of", "rather than", "against", "hate",
    "dislike", "reject",
]

POSITIVE_WORDS = [
    "prefer", "always use", "use", "like", "want", "love", "great",
    "exactly what i wanted", "perfect", "good", "yes",
]

NEGATION_WINDOW_CHARS = 40


@dataclass
class PreferenceSignal:
    category: str
    value: str
    sentiment: str      # "positive" | "negative"
    confidence: float   # 0-1, how sure the extractor is
    matched_text: str


class PreferenceExtractor:
    # Clause boundaries: negation scope shouldn't leak across independent
    # clauses ("Stop using Flask, I always want FastAPI instead." -- the
    # "stop using" in the first clause must not negate FastAPI in the
    # second clause just because it's within N characters).
    _CLAUSE_SPLIT = re.compile(r"[,;.!?]| but | and | while ")

    def extract(self, text: str) -> List[PreferenceSignal]:
        signals: List[PreferenceSignal] = []
        lowered = text.lower()

        # Split into clauses, remembering each clause's offset in the
        # original lowered string so matches map back correctly.
        clauses = []
        pos = 0
        for part in self._CLAUSE_SPLIT.split(lowered):
            idx = lowered.find(part, pos)
            if idx == -1:
                idx = pos
            clauses.append((idx, part))
            pos = idx + len(part)

        seen = set()
        for clause_start, clause in clauses:
            for category, values in LEXICON.items():
                for value, patterns in values.items():
                    if (category, value) in seen:
                        continue
                    for pattern in patterns:
                        match = re.search(pattern, clause)
                        if not match:
                            continue

                        window_start = max(0, match.start() - NEGATION_WINDOW_CHARS)
                        window = clause[window_start:match.start()]
                        after_window = clause[match.end():match.end() + NEGATION_WINDOW_CHARS]

                        is_negative = any(neg in window for neg in NEGATION_WORDS)
                        if "instead of" in window or "rather than" in window:
                            is_negative = True

                        sentiment = "negative" if is_negative else "positive"

                        strong_signal = any(
                            w in window or w in after_window for w in
                            ["prefer", "always", "never", "stop using", "instead of",
                             "don't", "avoid", "instead"]
                        )
                        confidence = 0.95 if strong_signal else 0.7

                        abs_start = clause_start + match.start()
                        abs_end = clause_start + match.end()
                        signals.append(PreferenceSignal(
                            category=category,
                            value=value,
                            sentiment=sentiment,
                            confidence=confidence,
                            matched_text=text[max(0, abs_start - 10):abs_end + 10],
                        ))
                        seen.add((category, value))
                        break

        return signals

    @staticmethod
    def known_categories() -> List[str]:
        return list(LEXICON.keys())

    @staticmethod
    def known_values(category: str) -> List[str]:
        return list(LEXICON.get(category, {}).keys())
