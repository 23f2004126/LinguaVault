from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import delete, func, select, text

from app.config import get_settings
from app.db import SessionLocal, init_db, is_postgres_database
from app.models import ChunkModel, HistoryModel, SourceModel, UserModel
from app.services.ingestion.chunker import chunk_text
from app.services.ingestion.parser import parse_uploaded_content, parse_web_content
from app.services.storage import build_storage_service
from app.services.auth import hash_password
from app.services.retrieval.embeddings import GeminiEmbeddingClient

ACTIVE_SOURCE_STATUSES = {"Uploaded", "Extracting", "Cleaning", "Indexing"}
STATUS_FALLBACKS = {
    "Needs review": ("Failed", "Review is recommended for this source."),
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DatabaseStore:
    def __init__(self) -> None:
        settings = get_settings()
        self.data_dir = settings.data_dir
        self.storage_dir = settings.storage_dir
        self.storage = build_storage_service()
        self.embedding_client = GeminiEmbeddingClient()
        self._ensure_layout()
        self._ensure_database()

    def _ensure_layout(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.storage_dir:
            (self.storage_dir / "uploads").mkdir(parents=True, exist_ok=True)
            (self.storage_dir / "cleaned").mkdir(parents=True, exist_ok=True)

    def _ensure_database(self) -> None:
        init_db()
        with SessionLocal() as session:
            demo_user = self._ensure_demo_user(session)
            existing = session.scalar(select(SourceModel.id).limit(1))
            if existing:
                self._assign_orphaned_records(session, demo_user.id)
                self._normalize_legacy_sources(session)
                self._backfill_missing_chunks(session)
                self._backfill_missing_embeddings(session)
                session.commit()
                return

            now = utcnow()
            seed_sources = [
                self._create_source_model(
                    source_id="src_1",
                    user_id=demo_user.id,
                    name="Employee Handbook.pdf",
                    kind="PDF",
                    language="English",
                    status="Ready",
                    status_detail="Processed 1 chunk and ready for chat.",
                    progress=100,
                    chunk_count=1,
                    updated_at=now - timedelta(minutes=20),
                ),
                self._create_source_model(
                    source_id="src_2",
                    user_id=demo_user.id,
                    name="Leave Policy FAQ.docx",
                    kind="DOCX",
                    language="Hindi",
                    status="Ready",
                    status_detail="Processed 1 chunk and ready for chat.",
                    progress=100,
                    chunk_count=1,
                    updated_at=now - timedelta(minutes=8),
                ),
                self._create_source_model(
                    source_id="src_3",
                    user_id=demo_user.id,
                    name="company.com/benefits",
                    kind="Webpage",
                    language="Spanish",
                    status="Failed",
                    status_detail="The webpage content needs review before chat.",
                    progress=100,
                    updated_at=now - timedelta(days=1),
                ),
            ]
            self._write_cleaned_text(
                "src_1",
                "Employees must submit leave requests at least 7 days before the intended date.",
            )
            self._write_cleaned_text(
                "src_2",
                "Employees should apply for leave before the planned date. This sample is still marked for cleaning.",
            )
            self._write_cleaned_text(
                "src_3",
                "Hybrid work details are extracted from the company benefits webpage. Review is still pending.",
            )

            seed_history = [
                HistoryModel(
                    id="hist_1",
                    user_id=demo_user.id,
                    question="How many paid leaves do employees get?",
                    answer_language="English",
                    source="Employee Handbook.pdf",
                    created_at=now - timedelta(hours=2),
                ),
                HistoryModel(
                    id="hist_2",
                    user_id=demo_user.id,
                    question="When should I apply for leave?",
                    answer_language="English",
                    source="Leave Policy FAQ.docx",
                    created_at=now - timedelta(hours=5),
                ),
            ]
            session.add_all(seed_sources + seed_history)
            session.flush()
            self._replace_chunks(
                session,
                source_id="src_1",
                cleaned_text="Employees must submit leave requests at least 7 days before the intended date.",
            )
            self._replace_chunks(
                session,
                source_id="src_2",
                cleaned_text=(
                    "Employees should apply for leave before the planned date. "
                    "This sample is still marked for cleaning."
                ),
            )
            self._replace_chunks(
                session,
                source_id="src_3",
                cleaned_text=(
                    "Hybrid work details are extracted from the company benefits webpage. "
                    "Review is still pending."
                ),
            )
            session.commit()

    def _ensure_demo_user(self, session: Any) -> UserModel:
        settings = get_settings()
        existing = session.scalar(select(UserModel).where(UserModel.email == settings.demo_user_email))
        if existing:
            return existing

        demo_user = UserModel(
            id="user_demo",
            email=settings.demo_user_email,
            password_hash=hash_password(settings.demo_user_password),
            created_at=utcnow(),
        )
        session.add(demo_user)
        session.flush()
        return demo_user

    def _assign_orphaned_records(self, session: Any, demo_user_id: str) -> None:
        sources = session.scalars(select(SourceModel).where(SourceModel.user_id.is_(None))).all()
        for source in sources:
            source.user_id = demo_user_id

        history_rows = session.scalars(select(HistoryModel).where(HistoryModel.user_id.is_(None))).all()
        for item in history_rows:
            item.user_id = demo_user_id

    def _normalize_legacy_sources(self, session: Any) -> None:
        for source in session.scalars(select(SourceModel)).all():
            normalized_status, normalized_detail = self._normalize_status(source.status, source.status_detail)
            source.status = normalized_status
            if normalized_detail and not source.status_detail:
                source.status_detail = normalized_detail

            existing_chunk_count = session.scalar(
                select(func.count()).select_from(ChunkModel).where(ChunkModel.source_id == source.id)
            ) or 0
            if source.status in ACTIVE_SOURCE_STATUSES and existing_chunk_count > 0:
                source.status = "Ready"
            if source.status == "Ready":
                source.status_detail = source.status_detail or f"Processed {existing_chunk_count} chunks and ready for chat."
                source.progress = 100
            elif source.progress is None:
                source.progress = 10
            if source.status == "Ready" and source.chunk_count is None:
                source.chunk_count = existing_chunk_count

    def _backfill_missing_chunks(self, session: Any) -> None:
        sources = session.scalars(select(SourceModel)).all()
        for source in sources:
            has_chunks = session.scalar(
                select(ChunkModel.id).where(ChunkModel.source_id == source.id).limit(1)
            )
            if has_chunks or not source.cleaned_path:
                continue

            if not source.cleaned_path or not self.storage.exists(key=source.cleaned_path):
                continue

            cleaned_text = self.storage.read_text(key=source.cleaned_path).strip()
            if cleaned_text:
                chunk_count = self._replace_chunks(session, source_id=source.id, cleaned_text=cleaned_text)
                if source.status == "Ready":
                    source.chunk_count = chunk_count
                    source.progress = 100
                    source.status_detail = source.status_detail or f"Processed {chunk_count} chunks and ready for chat."

    def _backfill_missing_embeddings(self, session: Any) -> None:
        chunks = session.scalars(select(ChunkModel).order_by(ChunkModel.id.asc())).all()
        for chunk in chunks:
            if not chunk.embedding_json:
                embedding = self.embedding_client.embed_text(
                    chunk.text,
                    task_type="RETRIEVAL_DOCUMENT",
                )
                chunk.embedding_json = json.dumps(embedding)
            if is_postgres_database():
                self._sync_pgvector_column(
                    session,
                    chunk_id=chunk.id,
                    embedding_json=chunk.embedding_json,
                )

    def _create_source_model(
        self,
        *,
        source_id: str,
        user_id: str,
        name: str,
        kind: str,
        language: str,
        status: str,
        updated_at: datetime,
        stored_path: Optional[str] = None,
        status_detail: Optional[str] = None,
        progress: Optional[int] = None,
        chunk_count: Optional[int] = None,
        processing_error: Optional[str] = None,
    ) -> SourceModel:
        cleaned_path = f"cleaned/{source_id}.txt"
        return SourceModel(
            id=source_id,
            user_id=user_id,
            name=name,
            kind=kind,
            language=language,
            status=status,
            status_detail=status_detail,
            progress=progress,
            chunk_count=chunk_count,
            processing_error=processing_error,
            updated_at=updated_at,
            stored_path=stored_path,
            cleaned_path=cleaned_path,
        )

    def _normalize_status(self, status: str, status_detail: Optional[str]) -> tuple[str, Optional[str]]:
        if status in STATUS_FALLBACKS:
            fallback_status, fallback_detail = STATUS_FALLBACKS[status]
            return fallback_status, status_detail or fallback_detail
        return status, status_detail

    def _source_to_public(self, source: SourceModel) -> dict[str, Any]:
        normalized_status, normalized_detail = self._normalize_status(source.status, source.status_detail)
        return {
            "id": source.id,
            "name": source.name,
            "kind": source.kind,
            "language": source.language,
            "status": normalized_status,
            "updated_at": source.updated_at,
            "progress": source.progress or 0,
            "status_detail": normalized_detail,
            "chunk_count": source.chunk_count,
            "cleaned_download_url": f"/sources/{source.id}/cleaned.txt",
        }

    def _source_to_detail_public(self, source: SourceModel) -> dict[str, Any]:
        public = self._source_to_public(source)
        cleaned_preview = None
        if source.cleaned_path:
            if self.storage.exists(key=source.cleaned_path):
                cleaned_preview = self.storage.read_text(key=source.cleaned_path).strip()[:1200]

        public.update(
            {
                "processing_error": source.processing_error,
                "cleaned_preview": cleaned_preview,
                "stored_reference": source.stored_path,
            }
        )
        return public

    def _history_to_public(self, item: HistoryModel) -> dict[str, Any]:
        return {
            "id": item.id,
            "question": item.question,
            "answer_language": item.answer_language,
            "source": item.source,
            "created_at": item.created_at,
        }

    def _write_cleaned_text(self, source_id: str, text: str) -> Path:
        key = f"cleaned/{source_id}.txt"
        self.storage.save_text(key=key, text=text.strip() + "\n")
        local_path = self.storage.local_path(key=key)
        return local_path or (self.storage_dir / key)

    def _replace_chunks(self, session: Any, *, source_id: str, cleaned_text: str) -> int:
        session.execute(delete(ChunkModel).where(ChunkModel.source_id == source_id))
        chunks = chunk_text(cleaned_text)
        chunk_models: list[ChunkModel] = []
        for index, text in enumerate(chunks):
            embedding = self.embedding_client.embed_text(
                text,
                task_type="RETRIEVAL_DOCUMENT",
            )
            chunk_models.append(
                ChunkModel(
                    source_id=source_id,
                    chunk_index=index,
                    text=text,
                    embedding_json=json.dumps(embedding),
                )
            )
        session.add_all(chunk_models)
        session.flush()
        if is_postgres_database():
            for chunk_model in chunk_models:
                self._sync_pgvector_column(
                    session,
                    chunk_id=chunk_model.id,
                    embedding_json=chunk_model.embedding_json,
                )
        return len(chunk_models)

    def _sync_pgvector_column(self, session: Any, *, chunk_id: int, embedding_json: str | None) -> None:
        if not embedding_json:
            return
        try:
            session.execute(
                text(
                    "UPDATE chunks "
                    "SET embedding_vector = CAST(:embedding AS vector) "
                    "WHERE id = :chunk_id"
                ),
                {
                    "embedding": self._embedding_json_to_vector_literal(embedding_json),
                    "chunk_id": chunk_id,
                },
            )
        except Exception:
            return

    def _embedding_json_to_vector_literal(self, embedding_json: str) -> str:
        values = json.loads(embedding_json)
        return "[" + ",".join(str(value) for value in values) + "]"

    def _update_source_stage(
        self,
        session: Any,
        *,
        source: SourceModel,
        status: str,
        progress: int,
        detail: str,
        language: Optional[str] = None,
        chunk_count: Optional[int] = None,
        processing_error: Optional[str] = None,
    ) -> None:
        source.status = status
        source.progress = progress
        source.status_detail = detail
        source.processing_error = processing_error
        if language:
            source.language = language
        if chunk_count is not None:
            source.chunk_count = chunk_count
        source.updated_at = utcnow()
        session.add(source)
        session.commit()

    def list_sources(self, *, user_id: str) -> list[dict[str, Any]]:
        with SessionLocal() as session:
            items = session.scalars(
                select(SourceModel)
                .where(SourceModel.user_id == user_id)
                .order_by(SourceModel.updated_at.desc())
            ).all()
            return [self._source_to_public(item) for item in items]

    def get_source(self, *, user_id: str, source_id: str) -> Optional[dict[str, Any]]:
        with SessionLocal() as session:
            item = session.scalar(
                select(SourceModel).where(SourceModel.id == source_id, SourceModel.user_id == user_id)
            )
            return self._source_to_public(item) if item else None

    def get_source_detail(self, *, user_id: str, source_id: str) -> Optional[dict[str, Any]]:
        with SessionLocal() as session:
            item = session.scalar(
                select(SourceModel).where(SourceModel.id == source_id, SourceModel.user_id == user_id)
            )
            return self._source_to_detail_public(item) if item else None

    def cleaned_file_path(self, *, user_id: str, source_id: str) -> Optional[Path]:
        with SessionLocal() as session:
            item = session.scalar(
                select(SourceModel).where(SourceModel.id == source_id, SourceModel.user_id == user_id)
            )
            if not item or not item.cleaned_path:
                return None
            return self.storage.local_path(key=item.cleaned_path)

    def cleaned_file_bytes(self, *, user_id: str, source_id: str) -> Optional[bytes]:
        with SessionLocal() as session:
            item = session.scalar(
                select(SourceModel).where(SourceModel.id == source_id, SourceModel.user_id == user_id)
            )
            if not item or not item.cleaned_path or not self.storage.exists(key=item.cleaned_path):
                return None
            return self.storage.read_bytes(key=item.cleaned_path)

    def list_retrieval_documents(self, *, user_id: str, source_id: Optional[str] = None) -> list[dict[str, Any]]:
        with SessionLocal() as session:
            query = (
                select(SourceModel, ChunkModel)
                .join(ChunkModel, ChunkModel.source_id == SourceModel.id)
                .where(SourceModel.user_id == user_id, SourceModel.status == "Ready")
            )
            if source_id:
                query = query.where(SourceModel.id == source_id)
            rows = session.execute(
                query.order_by(SourceModel.updated_at.desc(), ChunkModel.chunk_index.asc())
            ).all()
            return [
                {
                    "id": source.id,
                    "name": source.name,
                    "language": source.language,
                    "text": chunk.text,
                    "embedding": json.loads(chunk.embedding_json) if chunk.embedding_json else None,
                }
                for source, chunk in rows
            ]

    def list_history(self, *, user_id: str) -> list[dict[str, Any]]:
        with SessionLocal() as session:
            items = session.scalars(
                select(HistoryModel)
                .where(HistoryModel.user_id == user_id)
                .order_by(HistoryModel.created_at.desc())
            ).all()
            return [self._history_to_public(item) for item in items]

    def add_history(self, *, user_id: str, question: str, answer_language: str, source: str) -> dict[str, Any]:
        with SessionLocal() as session:
            item = HistoryModel(
                id=f"hist_{uuid4().hex[:8]}",
                user_id=user_id,
                question=question,
                answer_language=answer_language,
                source=source,
                created_at=utcnow(),
            )
            session.add(item)
            session.commit()
            session.refresh(item)
            return self._history_to_public(item)

    def clear_history(self, *, user_id: str) -> None:
        with SessionLocal() as session:
            for item in session.scalars(select(HistoryModel).where(HistoryModel.user_id == user_id)).all():
                session.delete(item)
            session.commit()

    def queue_uploaded_source(
        self,
        *,
        user_id: str,
        filename: str,
        kind: str,
        content: bytes,
    ) -> dict[str, Any]:
        source_id = f"src_{uuid4().hex[:8]}"
        safe_name = Path(filename).name or "uploaded-file"
        stored_name = f"{source_id}_{safe_name}"
        upload_key = f"uploads/{stored_name}"
        self.storage.save_bytes(key=upload_key, content=content)

        with SessionLocal() as session:
            source = self._create_source_model(
                source_id=source_id,
                user_id=user_id,
                name=safe_name,
                kind=kind,
                language="Detecting",
                status="Uploaded",
                status_detail="Queued for background processing.",
                progress=5,
                updated_at=utcnow(),
                stored_path=upload_key,
            )
            session.add(source)
            session.commit()
            session.refresh(source)
            return self._source_to_public(source)

    def queue_web_source(self, *, user_id: str, url: str) -> dict[str, Any]:
        source_id = f"src_{uuid4().hex[:8]}"
        name = url.replace("https://", "").replace("http://", "")
        stored_name = f"{source_id}.url.txt"
        upload_key = f"uploads/{stored_name}"
        self.storage.save_text(key=upload_key, text=url.strip())

        with SessionLocal() as session:
            source = self._create_source_model(
                source_id=source_id,
                user_id=user_id,
                name=name,
                kind="Webpage",
                language="Detecting",
                status="Uploaded",
                status_detail="Queued for background processing.",
                progress=5,
                updated_at=utcnow(),
                stored_path=upload_key,
            )
            session.add(source)
            session.commit()
            session.refresh(source)
            return self._source_to_public(source)

    def process_source(self, *, user_id: str, source_id: str) -> None:
        with SessionLocal() as session:
            source = session.scalar(
                select(SourceModel).where(SourceModel.id == source_id, SourceModel.user_id == user_id)
            )
            if not source:
                return

            try:
                self._update_source_stage(
                    session,
                    source=source,
                    status="Extracting",
                    progress=20,
                    detail="Extracting readable text from the source.",
                )

                if source.kind == "Webpage":
                    url = self.storage.read_text(key=source.stored_path or "").strip()
                    self._update_source_stage(
                        session,
                        source=source,
                        status="Cleaning",
                        progress=45,
                        detail="Cleaning webpage text and removing clutter.",
                    )
                    parsed = parse_web_content(url=url)
                else:
                    content = self.storage.read_bytes(key=source.stored_path or "")
                    self._update_source_stage(
                        session,
                        source=source,
                        status="Cleaning",
                        progress=45,
                        detail="Cleaning extracted text and normalizing formatting.",
                    )
                    parsed = parse_uploaded_content(
                        filename=source.name,
                        kind=source.kind,
                        content=content,
                    )

                if not parsed.cleaned_text:
                    self._write_cleaned_text(source_id, parsed.warning or "No readable text was extracted.")
                    self._update_source_stage(
                        session,
                        source=source,
                        status="Failed",
                        progress=100,
                        detail=parsed.warning or "We could not prepare this source for search.",
                        processing_error=parsed.warning or "No readable text extracted.",
                    )
                    return

                self._update_source_stage(
                    session,
                    source=source,
                    status="Indexing",
                    progress=78,
                    detail="Creating searchable chunks and embeddings.",
                    language=parsed.detected_language,
                )

                self._write_cleaned_text(source_id, parsed.cleaned_text)
                chunk_count = self._replace_chunks(session, source_id=source_id, cleaned_text=parsed.cleaned_text)
                final_detail = parsed.warning or f"Processed {chunk_count} chunks and ready for chat."
                self._update_source_stage(
                    session,
                    source=source,
                    status="Ready",
                    progress=100,
                    detail=final_detail,
                    language=parsed.detected_language,
                    chunk_count=chunk_count,
                    processing_error=None,
                )
            except Exception as exc:
                self._write_cleaned_text(source_id, f"Processing failed: {exc}")
                self._update_source_stage(
                    session,
                    source=source,
                    status="Failed",
                    progress=100,
                    detail="Processing failed. You can review the cleaned text output for details.",
                    processing_error=str(exc),
                )

    def primary_source_name(self, *, user_id: str, source_id: Optional[str] = None) -> str:
        with SessionLocal() as session:
            query = select(SourceModel).where(SourceModel.user_id == user_id)
            if source_id:
                query = query.where(SourceModel.id == source_id)
            item = session.scalar(query.order_by(SourceModel.updated_at.desc()))
            return item.name if item else "Uploaded source"


store = DatabaseStore()
