"""Lottie Buddy1 real Gemini chatbot service with per-student history & strict error handling.

Security guarantees:
- Reads GEMINI_API_KEY exclusively from backend environment (`app.config.settings`).
- Sends API key via `x-goog-api-key` header (never in URL query string).
- Never logs, prints, or returns secret keys.
- Never returns hardcoded/fake chatbot answers when Gemini fails.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx
from sqlalchemy.orm import Session

from app.ai.llm_provider import sanitize_error_text
from app.config import settings
from app.models.chatbot import ChatConversation, ChatMessage

logger = logging.getLogger(__name__)

SUPPORTED_SUBJECTS = (
    "Physics",
    "Chemistry",
    "Mathematics",
    "Biology",
    "Computer Science",
    "English",
)

SYSTEM_PROMPT = (
    "You are Lottie Buddy, a friendly, accurate, encouraging CBSE Class 12 study companion. "
    "You help students with Physics, Chemistry, Mathematics, Biology, Computer Science, and English. "
    "You can explain conceptual questions, numerical problems step by step, derivations, balanced "
    "chemical equations, Python/SQL programming doubts, grammar, and literature analysis. "
    "Keep explanations clear, structured, and exam-oriented for CBSE Class 12. "
    "Never ask the student for their name; you already know who they are from the application. "
    "If a question is unclear, ask a brief clarifying question about the topic."
)


@dataclass
class ChatProviderResult:
    ok: bool
    reply: str | None
    provider: str
    model: str
    latency_ms: int
    error_code: str | None = None
    error_message: str | None = None


def _build_gemini_contents(
    history: list[ChatMessage], new_message: str, subject_name: str | None
) -> list[dict]:
    contents: list[dict] = []
    # Include up to last 12 successful turns for follow-up context
    relevant = [m for m in history if m.status == "ok"][-12:]
    for msg in relevant:
        role = "model" if msg.role == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg.content}]})

    user_text = new_message.strip()
    if subject_name and subject_name in SUPPORTED_SUBJECTS:
        user_text = f"[Subject: {subject_name}]\n{user_text}"
    contents.append({"role": "user", "parts": [{"text": user_text}]})
    return contents


def call_gemini_chat(
    history: list[ChatMessage],
    new_message: str,
    student_name: str,
    subject_name: str | None = None,
) -> ChatProviderResult:
    api_key = (settings.GEMINI_API_KEY or "").strip()
    model = (settings.GEMINI_MODEL or "gemini-2.5-flash").strip()
    start = time.perf_counter()

    if not api_key:
        elapsed = int((time.perf_counter() - start) * 1000)
        return ChatProviderResult(
            ok=False,
            reply=None,
            provider="gemini",
            model=model,
            latency_ms=elapsed,
            error_code="configuration_required",
            error_message=(
                "Gemini API key is not configured on the server. "
                "Please set GEMINI_API_KEY in backend/.env and restart the backend."
            ),
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    system_text = (
        f"{SYSTEM_PROMPT}\n"
        f"The authenticated student's first name is {student_name.strip().split(' ')[0] or 'Student'}."
    )
    payload = {
        "system_instruction": {"parts": [{"text": system_text}]},
        "contents": _build_gemini_contents(history, new_message, subject_name),
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 1200,
        },
    }

    try:
        resp = httpx.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=settings.AI_API_TIMEOUT_SECONDS,
        )
        elapsed = int((time.perf_counter() - start) * 1000)

        if resp.status_code in (401, 403):
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="invalid_api_key",
                error_message="Gemini API authentication failed. Please check GEMINI_API_KEY in backend/.env.",
            )
        if resp.status_code == 404:
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="model_not_found",
                error_message=(
                    f"Configured Gemini model '{model}' was not found or is unavailable. "
                    "Update GEMINI_MODEL in backend/.env (e.g., gemini-2.5-flash)."
                ),
            )
        if resp.status_code == 429:
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="rate_limited",
                error_message="Lottie Buddy is receiving too many requests right now (rate limit reached). Please try again in a moment.",
            )
        if resp.status_code >= 400:
            body_preview = sanitize_error_text(resp.text, [api_key])
            logger.warning("Gemini chat HTTP %s (model=%s): %s", resp.status_code, model, body_preview)
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="api_error",
                error_message=f"Gemini API returned an error (HTTP {resp.status_code}). Please try again.",
            )

        body = resp.json()
        candidates = body.get("candidates") or []
        if not candidates:
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="invalid_response",
                error_message="Gemini returned an empty response. Please rephrase your question and try again.",
            )

        parts = (candidates[0].get("content") or {}).get("parts") or []
        reply_text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
        if not reply_text:
            return ChatProviderResult(
                ok=False,
                reply=None,
                provider="gemini",
                model=model,
                latency_ms=elapsed,
                error_code="invalid_response",
                error_message="Gemini returned no readable text. Please try again.",
            )

        return ChatProviderResult(
            ok=True,
            reply=reply_text,
            provider="gemini",
            model=model,
            latency_ms=elapsed,
        )

    except httpx.TimeoutException:
        elapsed = int((time.perf_counter() - start) * 1000)
        return ChatProviderResult(
            ok=False,
            reply=None,
            provider="gemini",
            model=model,
            latency_ms=elapsed,
            error_code="timeout",
            error_message=f"The request timed out after {int(settings.AI_API_TIMEOUT_SECONDS)}s. Please try again.",
        )
    except httpx.RequestError as exc:
        elapsed = int((time.perf_counter() - start) * 1000)
        safe = sanitize_error_text(str(exc), [api_key])
        logger.warning("Gemini chat network error: %s", safe)
        return ChatProviderResult(
            ok=False,
            reply=None,
            provider="gemini",
            model=model,
            latency_ms=elapsed,
            error_code="network_error",
            error_message="Unable to reach Gemini right now due to a network error. Check your internet connection and try again.",
        )
    except Exception as exc:
        elapsed = int((time.perf_counter() - start) * 1000)
        safe = sanitize_error_text(str(exc), [api_key])
        logger.warning("Gemini chat unexpected error: %s", safe)
        return ChatProviderResult(
            ok=False,
            reply=None,
            provider="gemini",
            model=model,
            latency_ms=elapsed,
            error_code="api_error",
            error_message="Unexpected error while contacting Lottie Buddy's AI service.",
        )


def ensure_conversation_owned(
    db: Session, conversation_id: int, student_id: int
) -> ChatConversation | None:
    return (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.student_id == student_id,
        )
        .first()
    )
