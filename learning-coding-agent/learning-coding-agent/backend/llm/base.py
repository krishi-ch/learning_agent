"""
Abstract LLM provider interface.

The rest of the application (Performance Element, Preference Extractor,
etc.) only ever talks to this interface, never to a concrete provider, so
swapping Ollama <-> OpenAI-compatible APIs is a one-line config change.
"""

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Every provider must implement a single `complete` method."""

    @abstractmethod
    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        """Return the model's raw text completion."""
        raise NotImplementedError

    @abstractmethod
    def is_available(self) -> bool:
        """Cheap, synchronous reachability check used by /health."""
        raise NotImplementedError
