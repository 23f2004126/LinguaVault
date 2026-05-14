from __future__ import annotations

import json
from typing import Any
from urllib import error, request

from app.config import get_settings


class GroqClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = settings.groq_api_key
        self.model = settings.groq_model

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, *, messages: list[dict[str, str]], temperature: float = 0.1) -> str | None:
        if not self.configured:
            return None

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=data,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=45) as response:
                body: dict[str, Any] = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, ValueError):
            return None

        choices = body.get("choices", [])
        if not choices:
            return None
        message = choices[0].get("message", {})
        content = message.get("content")
        return content.strip() if isinstance(content, str) else None
