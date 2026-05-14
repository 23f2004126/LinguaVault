from __future__ import annotations

from dataclasses import dataclass

from app.config import get_settings
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.groq_client import GroqClient
from app.services.llm.language_policy import clean_answer_text, deterministic_grounded_answer, has_reliable_support, no_answer_message, placeholder_grounded_answer
from app.services.llm.prompts import build_grounded_prompt
from app.services.retrieval.types import RetrievedChunk


@dataclass
class AnswerResult:
    answer: str
    answer_language: str
    citations: list[str]


class AnswerGenerator:
    def __init__(self) -> None:
        settings = get_settings()
        self.gemini = GeminiClient()
        self.groq = GroqClient()
        self.primary_provider = settings.generation_primary_provider.lower()
        self.fallback_provider = settings.generation_fallback_provider.lower()

    def _generate_with_provider(self, provider: str, *, prompt: str) -> str | None:
        if provider == "gemini":
            return self.gemini.generate(prompt=prompt)
        if provider == "groq":
            return self.groq.generate(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Answer only from the provided context. "
                            "Use the requested answer language exactly. Do not invent facts."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ]
            )
        return None

    def generate(self, *, question: str, answer_language: str, chunks: list[RetrievedChunk]) -> AnswerResult:
        if not chunks:
            return AnswerResult(
                answer=no_answer_message(answer_language),
                answer_language=answer_language,
                citations=[],
            )
        if not has_reliable_support(question, chunks):
            return AnswerResult(
                answer=no_answer_message(answer_language),
                answer_language=answer_language,
                citations=[],
            )

        deterministic_answer = deterministic_grounded_answer(question, answer_language, chunks)
        if deterministic_answer:
            return AnswerResult(
                answer=clean_answer_text(deterministic_answer),
                answer_language=answer_language,
                citations=[f"{chunk.source_name} · score {chunk.score:.2f}" for chunk in chunks],
            )

        prompt = build_grounded_prompt(question=question, answer_language=answer_language, chunks=chunks)
        citations = [f"{chunk.source_name} · score {chunk.score:.2f}" for chunk in chunks]

        provider_order = [self.primary_provider]
        if self.fallback_provider and self.fallback_provider not in provider_order:
            provider_order.append(self.fallback_provider)

        for provider in provider_order:
            generated = self._generate_with_provider(provider, prompt=prompt)
            if generated:
                cleaned = clean_answer_text(generated)
                answer_citations = [] if cleaned == no_answer_message(answer_language) else citations
                return AnswerResult(
                    answer=cleaned,
                    answer_language=answer_language,
                    citations=answer_citations,
                )

        answer = clean_answer_text(placeholder_grounded_answer(answer_language, question, chunks))
        answer_citations = [] if answer == no_answer_message(answer_language) else citations

        return AnswerResult(
            answer=answer,
            answer_language=answer_language,
            citations=answer_citations,
        )
