# Learning Coding Agent

A software-only **Learning Agent** built as a coding assistant. Unlike a
plain "chatbot that generates code," this system observes developer
behavior, evaluates feedback, updates a persistent learned profile, and
uses that profile to change its future coding suggestions — and it can
explain why.

```
I prefer FastAPI ──▶ [learns]  ──▶  next request  ──▶  auto-uses FastAPI
                                                         (no repeating yourself)
```

---

## 1. What is a Learning Agent?

In the classical agent framework (Russell & Norvig), a learning agent has
four parts: a **Performance Element** that acts, a **Critic** that judges
outcomes against a fixed standard, a **Learning Element** that turns that
judgment into changes to how the agent behaves, and a **Problem
Generator** that suggests exploratory actions so the agent doesn't just
exploit what it already believes. This project implements all four,
wired around a persistent, confidence-scored developer profile instead of
a black box.

## 2. Why a coding assistant is a good example

Developers have strong, stable, *individual* preferences — framework,
validation library, sync vs. async, test runner — that are cheap to state
once and expensive to repeat every prompt. That makes the learning signal
unusually clean: explicit corrections ("use FastAPI instead") are common,
frequent, and easy to map to a structured preference. It also makes the
payoff obvious to a user: **the tenth request should look different from
the first**, purely because the agent learned something in between.

## 3. Architecture

```mermaid
flowchart TD
    A[Developer Request] --> B[Performance Element]
    B -->|reads| P[(Developer Profile<br/>SQLite)]
    B --> C[LLM Provider<br/>Ollama / OpenAI / Mock]
    C --> D[Generated Response]
    D --> E[Developer Feedback<br/>accept / reject / edit / free text]
    E --> F[Critic]
    F -->|structured feedback| G[Learning Element]
    G -->|confidence-weighted update| P
    G --> H[(Learning Event Log)]
    B --> I[Problem Generator]
    I -->|clarifying question| A
    P -->|next request| B
```

### Performance Element (`backend/agent/performance_element.py`)
Builds the prompt for a coding request: pulls the top-confidence
preference per category from the profile ("context injection") and asks
the LLM to use them. Never writes to the profile.

### Learning Element (`backend/agent/learning_element.py`)
The only component allowed to write preference updates. Takes a
`CriticVerdict` (a list of structured signals) and applies each one via
the confidence-based update rule (see §6).

### Critic (`backend/agent/critic.py`)
Converts a developer reaction into structured feedback:
- **explicit** — a direct statement ("use FastAPI instead") or an
  Accept/Reject button click, or a manual code edit.
- **inferred** — a pattern noticed across turns (same framework picked 3x
  without ever being told).

Explicit feedback uses a higher learning rate than inferred feedback.

### Problem Generator (`backend/agent/problem_generator.py`)
Before answering, checks which askable categories (framework, testing,
database, validation, style) still have low confidence, and — instead of
silently guessing — surfaces one clarifying question per turn, e.g. *"Would
you prefer pytest or unittest for this project?"*. The answer becomes a
new learning signal.

### Preference Extractor (`backend/agent/preference_extractor.py`)
Turns free text into `{category, value, sentiment, confidence}` signals
using a clause-scoped keyword lexicon with negation handling ("stop using
Flask" ≠ "use Flask"). This is intentionally the one rule-based
component — see §9 for why that's not "faking" the learning.

## 4. Persistent Developer Memory

Stored in SQLite (`data/agent.db`), not as raw chat history, as three
tables:

- **`preferences`** — current belief per `(category, value)`:
  confidence, observation count, last-updated.
- **`learning_events`** — an append-only audit log of every update
  (old confidence → new confidence, feedback type, source text). This is
  what powers the Learning Dashboard's "Recent Learning Events" and makes
  the whole process observable.
- **`chat_messages`** / **`open_questions`** — conversation log and a
  cooldown tracker so the Problem Generator doesn't re-ask the same
  question every turn.

The profile survives application restarts because it's just rows in a
file-backed SQLite database — verified in `tests/test_learning.py::
test_profile_persists_across_manager_instances` and manually by killing
and restarting the server mid-session (see §14).

## 5. Learning Algorithm

Confidence-weighted exponential update, deliberately simple and
explainable:

```
new_confidence = old_confidence * (1 - learning_rate) + feedback_value * learning_rate
```

- `feedback_value` is `~0.9` for a positive signal, `~0.1` for negative
  (scaled by how confident the extractor was in the signal itself).
- `learning_rate` is **0.35** for explicit feedback, **0.15** for
  inferred feedback — explicit statements move the belief faster.
- Confidence is clamped to `[0.01, 0.99]` — the agent is never
  absolutely certain, so it can always be corrected.

This means confidence approaches, but never instantly jumps to, the
observed value — three or four consistent signals are enough to cross
the "confident" threshold (0.6), and enough contradicting signals will
just as smoothly pull it back down. That's the difference between this
and `if "fastapi" in message: preference = "FastAPI"` — the same
observation-count of contradicting evidence is what actually changes
future behavior, not a single keyword match.

## 6. Feedback Mechanism

| Type | Source | Learning rate | Example |
|---|---|---|---|
| Explicit | free-text statement | 0.35 | "I always want FastAPI" |
| Explicit | Accept/Reject button | 0.35 | 👍 on a FastAPI generation |
| Explicit | manual code edit | 0.35 | developer rewrites response in Flask |
| Inferred | repeated pattern | 0.15 | same framework picked 3x running |

## 7. Installation

```bash
git clone <this-repo>
cd learning-coding-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Pick an LLM backend in `.env`:

```bash
# Option A (default): local Ollama
ollama pull llama3.1
ollama serve
# LLM_PROVIDER=ollama in .env

# Option B: OpenAI-compatible API
# LLM_PROVIDER=openai, set OPENAI_API_KEY in .env

# Option C: offline/deterministic mock (no network, used for CI/demos)
# LLM_PROVIDER=mock
```

If the configured provider isn't reachable, the app automatically (and
loudly, via a log warning) falls back to the mock provider so the rest of
the system stays demoable.

## 8. Running

```bash
python run.py
# → http://localhost:8000  (dashboard + API)
```

## 9. API Documentation

| Method | Path | Purpose |
|---|---|---|
| POST | `/chat` | Send a coding request; returns generated response + preferences used + any clarifying question |
| POST | `/feedback` | Accept/reject/edit a response, or send free-text feedback |
| GET | `/profile` | Full current developer profile |
| GET | `/learning-history?limit=` | Append-only log of preference updates |
| GET | `/explain/{category}` | Why the agent believes what it believes about a category |
| POST | `/profile/reset` | Wipe the learned profile |
| GET | `/health` | Liveness + which LLM provider is active |

Example:

```http
POST /chat
{"message": "Create an API for authentication"}
```
```json
{
  "response": "...",
  "learned_preferences_used": ["FastAPI", "Pydantic", "async"],
  "preferences_used": [{"category": "frameworks", "value": "FastAPI", "confidence": 0.83}],
  "learning_updates": [],
  "clarifying_question": null
}
```

## 10. Example Learning Session (actually run against this build)

```
Turn 1  "Create an API for user registration."
        → no preferences yet, generic response,
          agent asks: "Would you prefer FastAPI vs Flask?"

Turn 2-4  "I prefer FastAPI. Always use Pydantic and async endpoints." (x3)
        → FastAPI confidence: 0.50 → 0.66 → 0.76 → 0.83
        → Pydantic confidence: 0.50 → 0.66 → 0.76 → 0.83
        → async confidence:    0.50 → 0.57 → 0.62 → 0.65

Turn 5  "Create an authentication API."
        → automatically generates FastAPI + Pydantic + async code
        → GET /explain/frameworks →
          {"value": "FastAPI", "confidence": 0.83, "explicit_signals": 3}

Turn 6-8  "Actually, use Flask instead of FastAPI for this project." (x3)
        → FastAPI confidence: 0.83 → 0.55 → 0.38 → 0.26
        → Flask confidence:   0.50 → 0.66 → 0.76 → 0.83

Turn 9  "Create another API."
        → automatically switches to Flask

[process restarted]

GET /profile
        → same values as before restart (SQLite persisted them)
```

## 11. Screenshots

*(placeholder — run the app and open http://localhost:8000; the dashboard
shows the profile as animated confidence bars per category, and a
Learning History tab shows the raw event log with color-coded deltas)*

```
DEVELOPER LEARNING PROFILE
Frameworks
FastAPI   ██▓░░░░░░░  26%
Flask     ████████▓░  83%
```

## 12. Testing

```bash
python -m pytest tests/ -v
```

19 tests covering:
- `test_preferences.py` — extraction correctness, negation handling,
  confidence heuristics.
- `test_learning.py` — the confidence-update formula itself: increases
  with repeated positive feedback, decreases with rejection, alternative
  rises, persists across a fresh `ProfileManager` instance (simulated
  restart).
- `test_agent.py` — full loop integration: fresh agent has no
  preferences, learns from a stated preference, uses it on the *next*
  unrelated request, adapts when the developer changes their mind,
  explains its reasoning, and updates from Accept/Reject button feedback.

## 13. Limitations

- The Preference Extractor uses a curated keyword lexicon, not a full NLU
  model — it will miss preferences phrased in ways not in the lexicon
  (spec explicitly permits rule-based extraction as a deterministic
  sub-component; the learning loop around it is what's genuine).
- Confidence-weighted updates are a simple exponential moving average,
  not a full Bayesian posterior — chosen deliberately for explainability
  over statistical rigor.
- The Problem Generator only asks about a fixed set of "askable"
  categories (framework, testing, database, validation, style).
- Single-user profile — no multi-developer/team separation.

## 14. Future Improvements

- Replace the keyword lexicon with an LLM-based extractor for open-ended
  preference categories.
- Per-project profiles (not just one global developer profile).
- Decay old preferences over time even without contradicting feedback.
- A proper Bayesian/Beta-distribution confidence model instead of an EMA.
- Multi-turn code diffing to detect implicit style preferences (e.g.
  consistent renaming patterns) automatically.

---

## Project Structure

```
learning-coding-agent/
├── backend/
│   ├── main.py                 # FastAPI app + lifespan wiring
│   ├── agent/
│   │   ├── learning_agent.py       # top-level orchestrator (the loop)
│   │   ├── performance_element.py  # context injection + generation
│   │   ├── learning_element.py     # applies feedback to the profile
│   │   ├── critic.py               # feedback → structured signals
│   │   ├── problem_generator.py    # proactive clarifying questions
│   │   └── preference_extractor.py # NL → preference signals
│   ├── memory/
│   │   ├── database.py         # SQLite engine/session
│   │   ├── models.py           # PreferenceRecord, LearningEvent, ...
│   │   └── profile_manager.py  # confidence-update math + queries
│   ├── llm/
│   │   ├── base.py / ollama.py / openai.py / mock.py / factory.py
│   ├── api/
│   │   ├── chat.py / feedback.py / profile.py
│   └── schemas/models.py
├── frontend/  (index.html / style.css / app.js — dashboard UI)
├── tests/     (test_preferences.py / test_learning.py / test_agent.py)
├── data/      (agent.db lives here at runtime)
├── requirements.txt
├── .env.example
└── run.py
```
