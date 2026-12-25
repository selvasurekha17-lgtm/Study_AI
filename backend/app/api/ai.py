"""External AI configuration status and standalone CBSE rubric evaluation routes.

Never returns, logs, or accepts secret API keys via HTTP.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.ai.ai_service import (
    evaluate_descriptive_with_ai,
    evaluate_without_official_rubric_with_ai,
    get_ai_configuration_status,
    verify_ai_connectivity,
)
from app.api.deps import get_current_user
from app.database import get_db
from app.models.question import MarkingScheme, Question
from app.models.user import User

router = APIRouter(prefix="/ai", tags=["AI Evaluation Service"])


class AIEvaluateRequest(BaseModel):
    question_id: int
    student_answer: str = Field(min_length=1, max_length=8000)


@router.get("/status")
def ai_status(_current_user: User = Depends(get_current_user)):
    """Return safe, non-secret status of external AI API configuration."""
    return get_ai_configuration_status()


@router.post("/verify")
def ai_verify(_current_user: User = Depends(get_current_user)):
    """Verify live connectivity to the configured external AI provider (never exposes keys)."""
    return verify_ai_connectivity()


@router.post("/evaluate")
def evaluate_with_external_ai(
    payload: AIEvaluateRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Evaluate a descriptive CBSE Class 12 answer using the configured external AI API.

    If no API key is configured in backend/.env, returns HTTP 503 with a clear configuration
    message instead of pretending an AI evaluation was performed.
    """
    question = (
        db.query(Question)
        .options(joinedload(Question.marking_scheme).joinedload(MarkingScheme.points))
        .filter(Question.id == payload.question_id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    if question.question_type == "mcq":
        raise HTTPException(
            status_code=400,
            detail="MCQs are evaluated deterministically via test submission, not via external AI.",
        )
    if not question.marking_scheme or not question.marking_scheme.points:
        result = evaluate_without_official_rubric_with_ai(question, payload.student_answer.strip())
    else:
        result = evaluate_descriptive_with_ai(question, question.marking_scheme, payload.student_answer.strip())
    if not result.get("ok"):
        code_map = {
            "configuration_required": status.HTTP_503_SERVICE_UNAVAILABLE,
            "rate_limited": status.HTTP_429_TOO_MANY_REQUESTS,
            "invalid_api_key": status.HTTP_502_BAD_GATEWAY,
            "timeout": status.HTTP_504_GATEWAY_TIMEOUT,
            "network_error": status.HTTP_502_BAD_GATEWAY,
            "api_error": status.HTTP_502_BAD_GATEWAY,
            "invalid_response": status.HTTP_502_BAD_GATEWAY,
        }
        http_status = code_map.get(result.get("status", ""), status.HTTP_502_BAD_GATEWAY)
        raise HTTPException(
            status_code=http_status,
            detail={
                "status": result.get("status"),
                "provider": result.get("provider_used"),
                "message": result.get("configuration_message") or result.get("error_message"),
            },
        )

    return {
        "question_id": result["question_id"],
        "marks_awarded": result["marks_awarded"],
        "max_marks": result["max_marks"],
        "correct_points_identified": result["correct_points_identified"],
        "missing_points": result["missing_points"],
        "incorrect_concepts": result["incorrect_concepts"],
        "explanation": result["explanation"],
        "confidence": result["confidence"],
        "provider_used": result["provider_used"],
        "model_used": result["model_used"],
        "needs_manual_review": result["needs_manual_review"],
        "review_reason": result["review_reason"],
        "point_results": result["point_results"],
    }
