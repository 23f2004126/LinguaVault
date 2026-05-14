from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

SourceStatus = Literal["Uploaded", "Extracting", "Cleaning", "Indexing", "Ready", "Failed"]


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str


class UserPublic(BaseModel):
    id: str
    email: str
    created_at: datetime


class AuthRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=6)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class SourceItem(BaseModel):
    id: str
    name: str
    kind: Literal["PDF", "DOCX", "TXT", "CSV", "Webpage"]
    language: str
    status: SourceStatus
    updated_at: datetime
    progress: int = 0
    status_detail: Optional[str] = None
    chunk_count: Optional[int] = None
    cleaned_download_url: Optional[str] = None


class SourceListResponse(BaseModel):
    items: list[SourceItem]


class UploadResponse(BaseModel):
    source: SourceItem
    message: str


class SourceDetail(SourceItem):
    processing_error: Optional[str] = None
    cleaned_preview: Optional[str] = None
    stored_reference: Optional[str] = None


class SourceDetailResponse(BaseModel):
    source: SourceDetail


class WebIngestRequest(BaseModel):
    url: str = Field(min_length=1)
    language: str = "Auto"


class HistoryItem(BaseModel):
    id: str
    question: str
    answer_language: str
    source: str
    created_at: datetime


class HistoryListResponse(BaseModel):
    items: list[HistoryItem]


class ChatMessageRequest(BaseModel):
    question: str = Field(min_length=1)
    answer_language: str = "Same as user"
    source_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    answer_language: str
    source: str
    citations: list[str]
