"""
MockProvider: a deterministic, offline stand-in for a real LLM.

This is NOT a substitute for a real model -- it exists purely so that:
  (a) the app can boot and be demoed in environments with no network
      access to a real Ollama daemon or OpenAI-compatible endpoint
      (e.g. this build/test sandbox), and
  (b) automated tests can assert on predictable output without flakiness.

It builds a plausible-looking code skeleton by simple templating, driven
entirely by the `user_prompt` it's given -- which already contains the
injected developer profile (see performance_element.py). Swap in
OllamaProvider or OpenAIProvider for real generations; nothing else in the
codebase needs to change.
"""

import re

from backend.llm.base import LLMProvider


class MockProvider(LLMProvider):
    def is_available(self) -> bool:
        return True

    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        framework = self._extract(user_prompt, "framework") or "a minimal HTTP framework"
        validation = self._extract(user_prompt, "validation")
        style = self._extract(user_prompt, "style")
        database = self._extract(user_prompt, "database")
        testing = self._extract(user_prompt, "testing")

        task_match = re.search(r"Current task:\s*(.+)", user_prompt)
        task = task_match.group(1).strip() if task_match else "the requested endpoint"

        lines = [f"Here's an implementation for: {task}\n"]
        lines.append(f"Framework: {framework}")
        if validation:
            lines.append(f"Validation: {validation}")
        if style:
            lines.append(f"Style: {style}")
        if database:
            lines.append(f"Database: {database}")
        if testing:
            lines.append(f"Tests: {testing}")

        async_kw = "async def" if style and "async" in style.lower() else "def"
        lines.append("\n```python")
        if framework and "fastapi" in framework.lower():
            lines.append("from fastapi import FastAPI")
            if validation and "pydantic" in validation.lower():
                lines.append("from pydantic import BaseModel")
            lines.append("\napp = FastAPI()")
            if validation and "pydantic" in validation.lower():
                lines.append("\nclass RequestModel(BaseModel):")
                lines.append("    username: str")
                lines.append("    password: str")
            lines.append(f"\n@app.post('/endpoint')")
            lines.append(f"{async_kw} handler(payload: RequestModel):")
            lines.append("    # TODO: implement business logic")
            lines.append("    return {'status': 'ok'}")
        elif framework and "flask" in framework.lower():
            lines.append("from flask import Flask, request, jsonify")
            lines.append("\napp = Flask(__name__)")
            lines.append("\n@app.route('/endpoint', methods=['POST'])")
            lines.append("def handler():")
            lines.append("    data = request.get_json()")
            lines.append("    # TODO: implement business logic")
            lines.append("    return jsonify({'status': 'ok'})")
        else:
            lines.append("# TODO: pick a web framework and implement the endpoint")
        lines.append("```")

        return "\n".join(lines)

    @staticmethod
    def _extract(prompt: str, category_label: str):
        pattern = rf"{re.escape(category_label)}\s*:\s*([A-Za-z0-9_ ]+?)\s*[\(\-—]"
        match = re.search(pattern, prompt, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        pattern2 = rf"{re.escape(category_label)}\s*:\s*([A-Za-z0-9_ ]+)"
        match2 = re.search(pattern2, prompt, re.IGNORECASE)
        return match2.group(1).strip() if match2 else None
