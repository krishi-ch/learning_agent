"""
Ollama provider.

Talks to a local Ollama daemon (default http://localhost:11434). This is
the default provider for this project since the whole point is a
self-hosted, no-API-key-required coding assistant.

Requires `ollama serve` to be running locally with a model pulled, e.g.:

    ollama pull llama3.1
    ollama serve
"""

import os
import httpx

from backend.llm.base import LLMProvider

DEFAULT_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1")


class OllamaProvider(LLMProvider):
    def __init__(self, host: str = DEFAULT_HOST, model: str = DEFAULT_MODEL, timeout: float = 60.0):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.host}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "").strip()

    def is_available(self) -> bool:
        try:
            resp = httpx.get(f"{self.host}/api/tags", timeout=2.0)
            return resp.status_code == 200
        except Exception:
            return False
