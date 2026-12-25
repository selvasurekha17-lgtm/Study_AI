"""Student feedback & reviews endpoints (student submit own, admin view/reply)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.platform import StudentReview
from app.models.user import User

router = APIRouter(prefix="/reviews", tags=["Student Reviews"])


class CreateReviewRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    category: str = Field(default="overall", max_length=40)
    subject_name: str | None = Field(default=None, max_length=80)
    comment: str = Field(min_length=3, max_length=2000)


@router.get("/mine")
def my_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(StudentReview)
        .filter(StudentReview.student_id == current_user.id)
        .order_by(StudentReview.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "rating": r.rating,
            "category": r.category,
            "subject_name": r.subject_name,
            "comment": r.comment,
            "admin_reply": r.admin_reply,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_review(
    payload: CreateReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed_cats = {"overall", "chatbot", "tests", "games", "ui"}
    cat = payload.category.lower().strip()
    if cat not in allowed_cats:
        cat = "overall"
    rec = StudentReview(
        student_id=current_user.id,
        rating=payload.rating,
        category=cat,
        subject_name=(payload.subject_name or "").strip() or None,
        comment=payload.comment.strip(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "rating": rec.rating,
        "category": rec.category,
        "subject_name": rec.subject_name,
        "comment": rec.comment,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }
