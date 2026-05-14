from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RetrievalDocument:
    source_id: str
    source_name: str
    language: str
    text: str
    embedding: list[float] | None = None


@dataclass
class RetrievedChunk:
    source_id: str
    source_name: str
    language: str
    text: str
    score: float
