from fastapi import APIRouter, Depends

from app.models import UserModel
from app.schemas import HistoryItem, HistoryListResponse
from app.services.auth import get_current_user
from app.store import store

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=HistoryListResponse)
def list_history(current_user: UserModel = Depends(get_current_user)) -> HistoryListResponse:
    return HistoryListResponse(items=[HistoryItem(**item) for item in store.list_history(user_id=current_user.id)])


@router.delete("")
def clear_history(current_user: UserModel = Depends(get_current_user)) -> dict[str, str]:
    store.clear_history(user_id=current_user.id)
    return {"message": "History cleared"}
