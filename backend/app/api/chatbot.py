"""Lottie Buddy1 chatbot API routes — strictly authenticated & per-student isolated."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import settings
from app.database import get_db
from app.models.chatbot import ChatConversation, ChatMessage
from app.models.user import User
from app.services.chatbot_service import (
    SUPPORTED_SUBJECTS,
    call_gemini_chat,
    ensure_conversation_owned,
)
from app.services.version_service import get_active_lottie_json_content

router = APIRouter(prefix="/chatbot", tags=["Lottie Buddy1 Chatbot"])


class CreateConversationRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    subject_name: str | None = Field(default=None, max_length=80)


class SendChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None
    subject_name: str | None = Field(default=None, max_length=80)


def _serialize_message(m: ChatMessage) -> dict:
    return {
        "id": m.id,
        "conversation_id": m.conversation_id,
        "role": m.role,
        "content": m.content,
        "subject_name": m.subject_name,
        "status": m.status,
        "error_code": m.error_code,
        "provider": m.provider,
        "model": m.model,
        "latency_ms": m.latency_ms,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


def _first_name(user: User) -> str:
    raw = (user.full_name or "").strip()
    return raw.split(" ")[0] if raw else "Student"


@router.get("/meta")
def chatbot_meta(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return chatbot identity, authenticated greeting, supported subjects, and config state."""
    first = _first_name(current_user)
    return {
        "title": "I'm Lottie Buddy!",
        "subtitle": "Your CBSE Class 12 Study Companion.",
        "student_name": current_user.full_name,
        "student_first_name": first,
        "greeting": (
            f"Hi, {first}! 👋 I'm Lottie Buddy! Your CBSE Class 12 study companion. "
            "What would you like to learn today?"
        ),
        "subjects": list(SUPPORTED_SUBJECTS),
        "gemini_configured": bool((settings.GEMINI_API_KEY or "").strip()),
        "model": settings.GEMINI_MODEL,
    }


@router.get("/asset")
def active_lottie_asset(db: Session = Depends(get_db)):
    """Serve active Lottie Buddy1 animation JSON if present (no secrets)."""
    data = get_active_lottie_json_content(db)
    if data is None:
        raise HTTPException(status_code=404, detail="No active Lottie animation asset found.")
    return data


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    convs = (
        db.query(ChatConversation)
        .filter(ChatConversation.student_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(30)
        .all()
    )
    out = []
    for c in convs:
        msg_count = (
            db.query(ChatMessage)
            .filter(ChatMessage.conversation_id == c.id)
            .count()
        )
        out.append(
            {
                "id": c.id,
                "title": c.title,
                "subject_name": c.subject_name,
                "message_count": msg_count,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
        )
    return out


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: CreateConversationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subj = payload.subject_name if payload.subject_name in SUPPORTED_SUBJECTS else None
    conv = ChatConversation(
        student_id=current_user.id,
        title=(payload.title or "New Study Chat").strip()[:200],
        subject_name=subj,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {
        "id": conv.id,
        "title": conv.title,
        "subject_name": conv.subject_name,
        "messages": [],
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = ensure_conversation_owned(db, conversation_id, current_user.id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id == conv.id,
            ChatMessage.student_id == current_user.id,
        )
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "subject_name": conv.subject_name,
        "messages": [_serialize_message(m) for m in msgs],
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = ensure_conversation_owned(db, conversation_id, current_user.id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted."}


@router.post("/message")
def send_message(
    payload: SendChatMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    text = payload.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    subj = payload.subject_name if payload.subject_name in SUPPORTED_SUBJECTS else None

    if payload.conversation_id is not None:
        conv = ensure_conversation_owned(db, payload.conversation_id, current_user.id)
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        title = text[:60] + ("..." if len(text) > 60 else "")
        conv = ChatConversation(
            student_id=current_user.id,
            title=title,
            subject_name=subj,
        )
        db.add(conv)
        db.flush()

    prior_messages = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id == conv.id,
            ChatMessage.student_id == current_user.id,
        )
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )

    user_msg = ChatMessage(
        conversation_id=conv.id,
        student_id=current_user.id,
        role="user",
        content=text,
        subject_name=subj or conv.subject_name,
        status="ok",
    )
    db.add(user_msg)
    conv.updated_at = datetime.now(timezone.utc)
    if subj:
        conv.subject_name = subj
    db.commit()
    db.refresh(user_msg)

    # Call real Gemini API (never returns fake responses)
    result = call_gemini_chat(
        history=prior_messages,
        new_message=text,
        student_name=current_user.full_name,
        subject_name=subj or conv.subject_name,
    )

    if not result.ok:
        err_msg = ChatMessage(
            conversation_id=conv.id,
            student_id=current_user.id,
            role="assistant",
            content=result.error_message or "Sorry, something went wrong.",
            subject_name=subj or conv.subject_name,
            status="error",
            error_code=result.error_code,
            provider=result.provider,
            model=result.model,
            latency_ms=result.latency_ms,
        )
        db.add(err_msg)
        db.commit()
        db.refresh(err_msg)

        http_code_map = {
            "configuration_required": status.HTTP_503_SERVICE_UNAVAILABLE,
            "rate_limited": status.HTTP_429_TOO_MANY_REQUESTS,
            "timeout": status.HTTP_504_GATEWAY_TIMEOUT,
            "invalid_api_key": status.HTTP_502_BAD_GATEWAY,
            "model_not_found": status.HTTP_502_BAD_GATEWAY,
            "network_error": status.HTTP_502_BAD_GATEWAY,
            "invalid_response": status.HTTP_502_BAD_GATEWAY,
            "api_error": status.HTTP_502_BAD_GATEWAY,
        }
        raise HTTPException(
            status_code=http_code_map.get(result.error_code or "", status.HTTP_502_BAD_GATEWAY),
            detail={
                "error_code": result.error_code,
                "message": result.error_message,
                "conversation_id": conv.id,
                "user_message": _serialize_message(user_msg),
            },
        )

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        student_id=current_user.id,
        role="assistant",
        content=result.reply or "",
        subject_name=subj or conv.subject_name,
        status="ok",
        provider=result.provider,
        model=result.model,
        latency_ms=result.latency_ms,
    )
    db.add(bot_msg)
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(bot_msg)

    return {
        "conversation_id": conv.id,
        "conversation_title": conv.title,
        "user_message": _serialize_message(user_msg),
        "assistant_message": _serialize_message(bot_msg),
    }
