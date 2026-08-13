from backend.agent.preference_extractor import PreferenceExtractor


def test_extracts_positive_preference():
    ext = PreferenceExtractor()
    signals = ext.extract("I prefer FastAPI with Pydantic and async endpoints.")
    values = {(s.category, s.value, s.sentiment) for s in signals}
    assert ("frameworks", "FastAPI", "positive") in values
    assert ("validation", "Pydantic", "positive") in values
    assert ("style", "async", "positive") in values


def test_extracts_negative_preference():
    ext = PreferenceExtractor()
    signals = ext.extract("Stop using Flask, I always want FastAPI instead.")
    values = {(s.category, s.value, s.sentiment) for s in signals}
    assert ("frameworks", "Flask", "negative") in values
    assert ("frameworks", "FastAPI", "positive") in values


def test_explicit_statement_yields_high_confidence():
    ext = PreferenceExtractor()
    signals = ext.extract("I always prefer FastAPI.")
    fastapi_signal = next(s for s in signals if s.value == "FastAPI")
    assert fastapi_signal.confidence >= 0.9


def test_bare_mention_yields_moderate_confidence():
    ext = PreferenceExtractor()
    signals = ext.extract("Can you tell me about FastAPI?")
    fastapi_signal = next(s for s in signals if s.value == "FastAPI")
    assert 0.5 < fastapi_signal.confidence < 0.9


def test_no_false_positives_on_unrelated_text():
    ext = PreferenceExtractor()
    signals = ext.extract("What's the weather like today?")
    assert signals == []
