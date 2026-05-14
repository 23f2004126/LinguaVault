from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.services.llm.answer_generator import AnswerGenerator
from app.services.llm.language_policy import greeting_message, is_greeting_only, resolve_answer_language
from app.services.retrieval.reranker import RerankerService
from app.services.retrieval.types import RetrievalDocument
from app.services.retrieval.vector_search import VectorSearchService
from app.store import store


@dataclass
class ChatPipelineResult:
    answer: str
    answer_language: str
    source: str
    citations: list[str]


class ChatPipeline:
    def __init__(self) -> None:
        self.vector_search = VectorSearchService()
        self.reranker = RerankerService()
        self.answer_generator = AnswerGenerator()

    def run(
        self,
        *,
        user_id: str,
        question: str,
        answer_language: str,
        source_id: Optional[str] = None,
    ) -> ChatPipelineResult:
        resolved_language = resolve_answer_language(answer_language, question)
        primary_source_name = store.primary_source_name(user_id=user_id, source_id=source_id)

        if is_greeting_only(question):
            store.add_history(
                user_id=user_id,
                question=question,
                answer_language=resolved_language,
                source=primary_source_name,
            )
            return ChatPipelineResult(
                answer=greeting_message(resolved_language, primary_source_name),
                answer_language=resolved_language,
                source=primary_source_name,
                citations=[],
            )

        documents = [
            RetrievalDocument(
                source_id=item["id"],
                source_name=item["name"],
                language=item["language"],
                text=item["text"],
                embedding=item.get("embedding"),
            )
            for item in store.list_retrieval_documents(user_id=user_id, source_id=source_id)
        ]

        retrieved = self.vector_search.search(question=question, documents=documents)
        reranked = self.reranker.rerank(retrieved, question)
        answer = self.answer_generator.generate(
            question=question,
            answer_language=resolved_language,
            chunks=reranked,
        )

        primary_source = reranked[0].source_name if reranked else primary_source_name
        store.add_history(
            user_id=user_id,
            question=question,
            answer_language=answer.answer_language,
            source=primary_source,
        )

        return ChatPipelineResult(
            answer=answer.answer,
            answer_language=answer.answer_language,
            source=primary_source,
            citations=answer.citations,
        )
