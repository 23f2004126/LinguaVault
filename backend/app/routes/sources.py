from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from app.models import UserModel
from app.schemas import SourceDetail, SourceDetailResponse, SourceItem, SourceListResponse, UploadResponse, WebIngestRequest
from app.services.auth import get_current_user, get_optional_current_user, get_user_from_token
from app.store import store

router = APIRouter(prefix="/sources", tags=["sources"])

UPLOAD_KIND_MAP = {
    ".pdf": "PDF",
    ".doc": "DOCX",
    ".docx": "DOCX",
    ".txt": "TXT",
    ".csv": "CSV",
}


@router.get("", response_model=SourceListResponse)
def list_sources(current_user: UserModel = Depends(get_current_user)) -> SourceListResponse:
    return SourceListResponse(items=[SourceItem(**item) for item in store.list_sources(user_id=current_user.id)])


@router.get("/{source_id}", response_model=SourceDetailResponse)
def get_source(source_id: str, current_user: UserModel = Depends(get_current_user)) -> SourceDetailResponse:
    source = store.get_source_detail(user_id=current_user.id, source_id=source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return SourceDetailResponse(source=SourceDetail(**source))


@router.post("/upload", response_model=UploadResponse)
async def upload_source(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    language: str = Form("Auto"),
    current_user: UserModel = Depends(get_current_user),
) -> UploadResponse:
    suffix = Path(file.filename or "").suffix.lower()
    kind = UPLOAD_KIND_MAP.get(suffix, "TXT")
    content = await file.read()
    source = store.queue_uploaded_source(
        user_id=current_user.id,
        filename=file.filename or "Uploaded file",
        kind=kind,
        content=content,
    )
    background_tasks.add_task(store.process_source, user_id=current_user.id, source_id=source["id"])
    await file.close()
    return UploadResponse(
        source=SourceItem(**source),
        message="Upload accepted. Background processing has started and the source will update automatically.",
    )


@router.post("/web", response_model=UploadResponse)
def add_web_source(
    background_tasks: BackgroundTasks,
    payload: WebIngestRequest,
    current_user: UserModel = Depends(get_current_user),
) -> UploadResponse:
    source = store.queue_web_source(user_id=current_user.id, url=payload.url)
    background_tasks.add_task(store.process_source, user_id=current_user.id, source_id=source["id"])
    return UploadResponse(
        source=SourceItem(**source),
        message="Webpage accepted. Background processing has started and the source will update automatically.",
    )


@router.get("/{source_id}/cleaned.txt")
def download_cleaned_text(
    source_id: str,
    token: Optional[str] = Query(default=None),
    current_user: Optional[UserModel] = Depends(get_optional_current_user),
) -> FileResponse:
    if current_user is None and token is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    if current_user is None and token is not None:
        current_user = get_user_from_token(token)
    source = store.get_source(user_id=current_user.id, source_id=source_id)
    file_path = store.cleaned_file_path(user_id=current_user.id, source_id=source_id)
    file_bytes = None if file_path else store.cleaned_file_bytes(user_id=current_user.id, source_id=source_id)
    if not source or (not file_path and file_bytes is None):
        raise HTTPException(status_code=404, detail="Source not found")

    download_name = f"{Path(source['name']).stem or source['id']}-cleaned.txt"
    if file_bytes is not None:
        return Response(
            content=file_bytes,
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
        )
    return FileResponse(path=file_path, media_type="text/plain", filename=download_name)
