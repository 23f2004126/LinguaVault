from __future__ import annotations

from app.services.llm.language_policy import no_answer_message
from app.services.retrieval.types import RetrievedChunk


def build_grounded_prompt(*, question: str, answer_language: str, chunks: list[RetrievedChunk]) -> str:
    context = "\n".join(
        f"[{index + 1}] Source: {chunk.source_name}\n{chunk.text}"
        for index, chunk in enumerate(chunks)
    )
    missing_answer = no_answer_message(answer_language)
    return (
        "You are a multilingual document assistant.\n"
        "Use only the provided context.\n"
        f"Respond exclusively in {answer_language}.\n"
        "Do not switch to another language unless quoting a source term.\n"
        f"If the answer is missing or unsupported by the context, reply exactly with: {missing_answer}\n"
        "Keep the answer grounded, concise, and clear for a non-technical user.\n"
        "Prefer short point-wise answers that are easy to scan.\n"
        "Answer in 1 to 4 short sentences for simple questions, or use a short bullet list when there are multiple points.\n"
        "Use information from any relevant part of the provided context, not just the first passage.\n"
        "Do not paste raw document lines unless the user asks for a quote.\n"
        "When the user asks who a person is, explain that person's role or relevance from the document.\n"
        "When the user asks what a milestone or section is about, summarize it in plain language.\n\n"
        "If the user asks about problems, issues, pain points, or asks what problems user stories reflect, infer the underlying operational problems from the context and summarize them clearly.\n\n"
        f"Context:\n{context}\n\n"
        f"Question:\n{question}"
    )
