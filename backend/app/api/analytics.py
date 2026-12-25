"""Student dashboard, performance analytics, and personalized study recommendation routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.recommender import regenerate_study_recommendations
from app.api.deps import get_current_user
from app.database import get_db
from app.models.analytics import StudyRecommendation
from app.models.curriculum import Chapter, Subject
from app.models.user import User
from app.services.analytics_service import get_dashboard_summary, get_full_analytics

router = APIRouter(prefix="/analytics", tags=["Analytics & Recommendations"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_dashboard_summary(db, current_user.id)


@router.get("/performance")
def performance(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_full_analytics(db, current_user.id)


@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    recs = (
        db.query(StudyRecommendation)
        .filter(StudyRecommendation.student_id == current_user.id)
        .order_by(StudyRecommendation.generated_at.desc())
        .all()
    )
    if not recs:
        recs = regenerate_study_recommendations(db, current_user.id)

    subjects = {s.id: s for s in db.query(Subject).all()}
    chapters = {c.id: c.name for c in db.query(Chapter).all()}

    return [
        {
            "id": r.id,
            "subject_id": r.subject_id,
            "subject_name": subjects[r.subject_id].name if r.subject_id in subjects else "",
            "accent_color": subjects[r.subject_id].accent_color if r.subject_id in subjects else "#3b82f6",
            "chapter_id": r.chapter_id,
            "chapter_name": chapters.get(r.chapter_id) if r.chapter_id else None,
            "title": r.title,
            "description": r.description,
            "priority": r.priority,
            "recommendation_type": r.recommendation_type,
            "reason_metrics": r.reason_metrics,
            "suggested_day": r.suggested_day,
            "suggested_minutes": r.suggested_minutes,
            "is_completed": r.is_completed,
        }
        for r in recs
    ]


@router.post("/recommendations/refresh")
def refresh_recommendations(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    regenerate_study_recommendations(db, current_user.id)
    return recommendations(db, current_user)


@router.patch("/recommendations/{rec_id}/toggle")
def toggle_recommendation(rec_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rec = (
        db.query(StudyRecommendation)
        .filter(StudyRecommendation.id == rec_id, StudyRecommendation.student_id == current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    rec.is_completed = not rec.is_completed
    db.commit()
    return {"id": rec.id, "is_completed": rec.is_completed}
