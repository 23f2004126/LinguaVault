from __future__ import annotations

import re

from app.services.retrieval.types import RetrievedChunk


class RerankerService:
    def rerank(self, chunks: list[RetrievedChunk], question: str) -> list[RetrievedChunk]:
        lowered_question = question.lower()
        question_terms = {
            token
            for token in re.findall(r"[a-z0-9]+", lowered_question)
            if len(token) > 2 and token not in {"what", "when", "where", "which", "from", "that", "with"}
        }

        ranked: list[tuple[float, RetrievedChunk]] = []
        for chunk in chunks:
            text_lower = chunk.text.lower()
            boosted_score = chunk.score

            overlap = sum(1 for term in question_terms if term in text_lower)
            boosted_score += overlap * 0.03

            if any(term in lowered_question for term in ("problem", "problems", "issue", "issues", "challenge")):
                if any(marker in text_lower for marker in ("identified problems", "issues", "challenges", "impact")):
                    boosted_score += 0.35
                if any(marker in text_lower for marker in ("manual", "cash flow", "inventory", "credit", "udhaari")):
                    boosted_score += 0.1

            milestone_match = re.search(r"\bmilestone\s+\d+\b", lowered_question)
            if milestone_match and milestone_match.group(0) in text_lower:
                boosted_score += 0.4

            ranked.append((boosted_score, chunk))

        ranked.sort(key=lambda item: item[0], reverse=True)
        return [
            RetrievedChunk(
                source_id=chunk.source_id,
                source_name=chunk.source_name,
                language=chunk.language,
                text=chunk.text,
                score=score,
            )
            for score, chunk in ranked
        ]
