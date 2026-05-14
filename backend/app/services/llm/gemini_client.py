from __future__ import annotations

import json
from typing import Any
from urllib import error, request

from app.config import get_settings


class GeminiClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_generation_model

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, *, prompt: str) -> str | None:
        if not self.configured:
            return None

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}]
                }
            ]
        }
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            endpoint,
            data=data,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=45) as response:
                body: dict[str, Any] = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, ValueError):
            return None

        candidates = body.get("candidates", [])
        if not candidates:
            return None
        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        if not parts:
            return None
        text = parts[0].get("text")
        return text.strip() if isinstance(text, str) else None
