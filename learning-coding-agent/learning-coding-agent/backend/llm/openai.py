"""
OpenAI-compatible provider.

Works with the real OpenAI API or any OpenAI-compatible endpoint
(e.g. vLLM, LM Studio, OpenRouter) by overriding OPENAI_BASE_URL.
"""

import os
import httpx

from backend.llm.base import LLMProvider

DEFAULT_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str = None, base_url: str = DEFAULT_BASE_URL, model: str = DEFAULT_MODEL, timeout: float = 60.0):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    def is_available(self) -> bool:
        return bool(self.api_key)
