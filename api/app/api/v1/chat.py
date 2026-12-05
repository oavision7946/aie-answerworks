from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.permissions import active_user
from app.core.settings import Settings, get_settings
from app.db.models import User
from app.db.session import get_engine, get_session
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat_service
from app.services.conversation_service import ConversationNotFoundError
from app.services.llm.errors import LLMServiceError
from app.services.llm.registry import ProviderRegistry, get_registry
from app.services.rag.context import RagContext, get_rag_context
from app.services.rag.errors import RagError

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    db: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(active_user)],
    registry: Annotated[ProviderRegistry, Depends(get_registry)],
    settings: Annotated[Settings, Depends(get_settings)],
    engine: Annotated[Engine, Depends(get_engine)],
    rag: Annotated[RagContext, Depends(get_rag_context)],
) -> ChatResponse | StreamingResponse:
    """Send a message. Without `conversation_id` a new conversation is started.

    With `stream: true` the response is server-sent events (`delta`, `complete`, then `done` or
    `error`). The exchange is stored only after the model answers successfully. With a
    `request_key` that was already saved, the stored answer is returned and the model is not run.
    """
    try:
        if request.request_key is not None:  # already answered and saved: do not run it again
            saved = chat_service.saved_response(db, user, request.request_key)
            if saved is not None:
                if request.stream:
                    return StreamingResponse(
                        chat_service.replay_saved(saved), media_type="text/event-stream"
                    )
                return saved
        turn = chat_service.prepare(
            db, user, request, registry, settings.app.chat.history_messages, rag
        )
        if request.stream:
            return StreamingResponse(
                chat_service.stream_reply(lambda: Session(engine, expire_on_commit=False), turn),
                media_type="text/event-stream",
            )
        return chat_service.reply(db, turn)
    except ConversationNotFoundError:
        raise HTTPException(404, "Conversation not found.") from None
    except (LLMServiceError, RagError) as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc


@router.get("/chat/requests/{request_key}", response_model=ChatResponse)
def chat_request(
    request_key: str,
    db: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(active_user)],
) -> ChatResponse:
    """The stored answer to an earlier `POST /chat` with this `request_key`, or 404 if not saved.

    Use it after a dropped connection: a 404 means nothing was stored, so sending the message
    again is safe.
    """
    saved = chat_service.saved_response(db, user, request_key)
    if saved is None:
        raise HTTPException(404, "No saved answer for this request.")
    return saved
