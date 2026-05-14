from __future__ import annotations

from math import sqrt

from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, is_postgres_database
from app.services.retrieval.embeddings import GeminiEmbeddingClient
from app.services.retrieval.types import RetrievalDocument, RetrievedChunk


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot_product = sum(l * r for l, r in zip(left, right))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot_product / (left_norm * right_norm)


class VectorSearchService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.embedding_client = GeminiEmbeddingClient()

    def _use_pgvector(self) -> bool:
        backend = self.settings.retrieval_backend.lower()
        if backend == "pgvector":
            return is_postgres_database()
        if backend == "python":
            return False
        return is_postgres_database()

    def _query_literal(self, values: list[float]) -> str:
        return "[" + ",".join(str(value) for value in values) + "]"

    def _search_pgvector(
        self,
        query_embedding: list[float],
        *,
        top_k: int,
        source_ids: list[str],
    ) -> list[RetrievedChunk]:
        if not source_ids:
            return []

        source_filter_placeholders = []
        query_params: dict[str, object] = {
            "query_embedding": self._query_literal(query_embedding),
            "top_k": top_k,
        }
        for index, source_id in enumerate(source_ids):
            key = f"source_id_{index}"
            source_filter_placeholders.append(f":{key}")
            query_params[key] = source_id

        with SessionLocal() as session:
            try:
                rows = session.execute(
                    text(
                        "SELECT s.id AS source_id, s.name AS source_name, s.language AS language, "
                        "c.text AS text, "
                        "1 - (c.embedding_vector <=> CAST(:query_embedding AS vector)) AS score "
                        "FROM chunks c "
                        "JOIN sources s ON s.id = c.source_id "
                        "WHERE c.embedding_vector IS NOT NULL "
                        f"AND s.id IN ({', '.join(source_filter_placeholders)}) "
                        "ORDER BY c.embedding_vector <=> CAST(:query_embedding AS vector) "
                        "LIMIT :top_k"
                    ),
                    query_params,
                ).mappings().all()
            except Exception:
                return []

        return [
            RetrievedChunk(
                source_id=row["source_id"],
                source_name=row["source_name"],
                language=row["language"],
                text=row["text"],
                score=float(row["score"]),
            )
            for row in rows
        ]

    def search(
        self,
        *,
        question: str,
        documents: list[RetrievalDocument],
        top_k: int = 6,
    ) -> list[RetrievedChunk]:
        unique_source_ids = sorted({document.source_id for document in documents})

        # For a single small source, pass the whole source through retrieval so
        # profile/resume-style questions can use details spread across chunks.
        if len(unique_source_ids) == 1 and 0 < len(documents) <= 8:
            matches: list[RetrievedChunk] = []
            query_embedding = self.embedding_client.embed_text(
                question,
                task_type="RETRIEVAL_QUERY",
            )
            for document in documents:
                chunk_embedding = document.embedding or self.embedding_client.embed_text(
                    f"title: {document.source_name} | text: {document.text}",
                    task_type="RETRIEVAL_DOCUMENT",
                )
                score = cosine_similarity(query_embedding, chunk_embedding)
                matches.append(
                    RetrievedChunk(
                        source_id=document.source_id,
                        source_name=document.source_name,
                        language=document.language,
                        text=document.text,
                        score=score,
                    )
                )
            matches.sort(key=lambda item: item.score, reverse=True)
            return matches

        query_embedding = self.embedding_client.embed_text(
            question,
            task_type="RETRIEVAL_QUERY",
        )
        allowed_source_ids = unique_source_ids
        if self._use_pgvector():
            pgvector_matches = self._search_pgvector(
                query_embedding,
                top_k=top_k,
                source_ids=allowed_source_ids,
            )
            if pgvector_matches:
                return pgvector_matches

        matches: list[RetrievedChunk] = []

        for document in documents:
            chunk_embedding = document.embedding or self.embedding_client.embed_text(
                f"title: {document.source_name} | text: {document.text}",
                task_type="RETRIEVAL_DOCUMENT",
            )
            score = cosine_similarity(query_embedding, chunk_embedding)
            if score <= 0:
                continue
            matches.append(
                RetrievedChunk(
                    source_id=document.source_id,
                    source_name=document.source_name,
                    language=document.language,
                    text=document.text,
                    score=score,
                )
            )

        matches.sort(key=lambda item: item.score, reverse=True)
        return matches[:top_k]
