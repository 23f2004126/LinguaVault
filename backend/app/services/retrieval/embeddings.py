from __future__ import annotations

import json
from hashlib import sha256
from typing import List
from urllib import error, request

from app.config import get_settings


class GeminiEmbeddingClient:
    def __init__(self) -> None:
        self.api_key = get_settings().gemini_api_key

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def embed_text(self, text: str, *, task_type: str = "RETRIEVAL_DOCUMENT") -> List[float]:
        if not self.configured:
            return self._fallback_embedding(text)

        settings = get_settings()
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_embedding_model}:embedContent"
        )
        payload = {
            "model": f"models/{settings.gemini_embedding_model}",
            "taskType": task_type,
            "content": {
                "parts": [{"text": text}]
            }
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
            with request.urlopen(req, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (error.URLError, TimeoutError, ValueError):
            return self._fallback_embedding(text)

        embeddings = body.get("embedding", {}).get("values")
        if embeddings:
            return embeddings

        multi_embeddings = body.get("embeddings")
        if multi_embeddings:
            first = multi_embeddings[0]
            values = first.get("values") if isinstance(first, dict) else None
            if values:
                return values

        return self._fallback_embedding(text)

    def _fallback_embedding(self, text: str) -> List[float]:
        digest = sha256(text.encode("utf-8")).digest()
        return [round(byte / 255, 6) for byte in digest[:16]]
