"""
Factory that picks the configured LLM provider, with an automatic,
clearly-logged fallback to MockProvider if the configured provider isn't
reachable (e.g. Ollama isn't running). This keeps the app usable for
demos/tests without silently pretending a real model answered.
"""

import logging
import os

from backend.llm.base import LLMProvider
from backend.llm.ollama import OllamaProvider
from backend.llm.openai import OpenAIProvider
from backend.llm.mock import MockProvider

logger = logging.getLogger("llm.factory")


def get_provider() -> LLMProvider:
    provider_name = os.environ.get("LLM_PROVIDER", "ollama").lower()

    if provider_name == "ollama":
        provider = OllamaProvider()
    elif provider_name == "openai":
        provider = OpenAIProvider()
    elif provider_name == "mock":
        return MockProvider()
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {provider_name}")

    if not provider.is_available():
        logger.warning(
            "Configured LLM provider '%s' is not reachable. "
            "Falling back to MockProvider so the app remains usable. "
            "Start `ollama serve` (or set LLM_PROVIDER/OPENAI_API_KEY) for real generations.",
            provider_name,
        )
        return MockProvider()

    return provider
