from fastapi import APIRouter, Depends

from app.models import UserModel
from app.schemas import ChatMessageRequest, ChatResponse
from app.services.auth import get_current_user
from app.services.orchestration.chat_pipeline import ChatPipeline

router = APIRouter(prefix="/chat", tags=["chat"])
pipeline = ChatPipeline()


@router.post("", response_model=ChatResponse)
def chat(message: ChatMessageRequest, current_user: UserModel = Depends(get_current_user)) -> ChatResponse:
    result = pipeline.run(
        user_id=current_user.id,
        question=message.question,
        answer_language=message.answer_language,
        source_id=message.source_id,
    )
    return ChatResponse(
        answer=result.answer,
        answer_language=result.answer_language,
        source=result.source,
        citations=result.citations,
    )
