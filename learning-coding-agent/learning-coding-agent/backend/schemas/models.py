from typing import Optional, List
from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str


class PreferenceUsed(BaseModel):
    category: str
    value: str
    confidence: float


class ClarifyingQuestion(BaseModel):
    category: str
    question: str


class ChatResponse(BaseModel):
    response: str
    learned_preferences_used: List[str]
    preferences_used: List[PreferenceUsed]
    learning_updates: List[dict]
    clarifying_question: Optional[ClarifyingQuestion] = None


class FeedbackRequest(BaseModel):
    action: Optional[str] = None  # "accept" | "reject" | "edit"
    preferences_used: List[PreferenceUsed] = []
    edited_text: Optional[str] = None
    free_text: Optional[str] = None


class FeedbackResponse(BaseModel):
    updates: List[dict]


class ExplainResponse(BaseModel):
    category: str
    value: str
    confidence: float
    observations: int
    explicit_signals: int
