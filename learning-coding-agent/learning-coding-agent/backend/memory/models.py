"""
SQLAlchemy ORM models for the Learning Agent's persistent memory.

We deliberately do NOT store raw conversation transcripts as the "memory".
Instead we store:
  - PreferenceRecord: one row per (category, value) the agent has ever
    observed, with a running confidence score.
  - LearningEvent: an append-only audit log of every update made to a
    PreferenceRecord, so the learning process is observable/explainable.
  - ChatMessage: light conversation log, used only for the chat UI and for
    the Problem Generator to check "have we asked about X recently".
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Text,
    Boolean,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class PreferenceRecord(Base):
    """The current, up-to-date belief about a single preference value."""

    __tablename__ = "preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, index=True)  # e.g. "frameworks"
    value = Column(String(128), nullable=False, index=True)    # e.g. "FastAPI"
    confidence = Column(Float, nullable=False, default=0.5)
    observations = Column(Integer, nullable=False, default=0)
    last_updated = Column(DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            "category": self.category,
            "value": self.value,
            "confidence": round(self.confidence, 4),
            "observations": self.observations,
            "last_updated": self.last_updated.isoformat(),
        }


class LearningEvent(Base):
    """Append-only audit trail of every preference update."""

    __tablename__ = "learning_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    category = Column(String(64), nullable=False)
    value = Column(String(128), nullable=False)
    old_confidence = Column(Float, nullable=False)
    new_confidence = Column(Float, nullable=False)
    feedback_type = Column(String(32), nullable=False)  # explicit | inferred
    source_text = Column(Text, nullable=True)

    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat(),
            "category": self.category,
            "value": self.value,
            "old_confidence": round(self.old_confidence, 4),
            "new_confidence": round(self.new_confidence, 4),
            "delta": round(self.new_confidence - self.old_confidence, 4),
            "feedback_type": self.feedback_type,
            "source_text": self.source_text,
        }


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    role = Column(String(16), nullable=False)  # "user" | "assistant"
    content = Column(Text, nullable=False)
    preferences_used = Column(Text, nullable=True)  # JSON-encoded list
    turn_id = Column(String(36), nullable=True, index=True)

    def to_dict(self):
        return {
            "timestamp": self.timestamp.isoformat(),
            "role": self.role,
            "content": self.content,
            "preferences_used": self.preferences_used,
            "turn_id": self.turn_id,
        }


class OpenQuestion(Base):
    """Tracks categories the Problem Generator has asked about, to avoid
    re-asking the same question every turn."""

    __tablename__ = "open_questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False, unique=True)
    asked_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    resolved = Column(Boolean, nullable=False, default=False)
