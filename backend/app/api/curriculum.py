"""CBSE Class 12 curriculum endpoints (strictly the 6 Class 12 subjects)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database import get_db
from app.models.analytics import QuestionHistory, StudentPerformance
from app.models.curriculum import Chapter, Subject
from app.models.question import Question
from app.models.user import User

router = APIRouter(prefix="/subjects", tags=["Curriculum"])


@router.get("")
def list_subjects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subjects = (
        db.query(Subject)
        .filter(Subject.class_level == 12, Subject.is_active.is_(True))
        .order_by(Subject.display_order)
        .all()
    )

    # Counts of approved questions per subject (total, verified CBSE, demo)
    q_counts = dict(
        db.query(Question.subject_id, func.count(Question.id))
        .filter(Question.class_level == 12, Question.status == "approved")
        .group_by(Question.subject_id)
        .all()
    )
    verified_counts = dict(
        db.query(Question.subject_id, func.count(Question.id))
        .filter(Question.class_level == 12, Question.status == "approved", Question.is_demo.is_(False))
        .group_by(Question.subject_id)
        .all()
    )
    demo_counts = dict(
        db.query(Question.subject_id, func.count(Question.id))
        .filter(Question.class_level == 12, Question.status == "approved", Question.is_demo.is_(True))
        .group_by(Question.subject_id)
        .all()
    )
    # Student's attempted approved questions per subject
    attempted_counts = dict(
        db.query(Question.subject_id, func.count(QuestionHistory.id))
        .join(QuestionHistory, QuestionHistory.question_id == Question.id)
        .filter(
            QuestionHistory.student_id == current_user.id,
            Question.status == "approved",
        )
        .group_by(Question.subject_id)
        .all()
    )
    perfs = {
        p.subject_id: p
        for p in db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == current_user.id,
            StudentPerformance.chapter_id.is_(None),
            StudentPerformance.topic_id.is_(None),
        )
        .all()
    }

    result = []
    for s in subjects:
        total_q = int(q_counts.get(s.id, 0))
        att_q = int(attempted_counts.get(s.id, 0))
        fresh_q = max(0, total_q - att_q)
        completion_pct = round((att_q / total_q * 100.0), 1) if total_q > 0 else 0.0
        perf = perfs.get(s.id)
        result.append(
            {
                "id": s.id,
                "name": s.name,
                "slug": s.slug,
                "code": s.code,
                "class_level": s.class_level,
                "description": s.description,
                "accent_color": s.accent_color,
                "icon_name": s.icon_name,
                "game_name": s.game_name,
                "max_board_marks": s.max_board_marks,
                "chapters_count": len(s.chapters),
                "available_questions": total_q,
                "verified_cbse_questions": int(verified_counts.get(s.id, 0)),
                "demo_questions": int(demo_counts.get(s.id, 0)),
                "attempted_questions": att_q,
                "fresh_questions_remaining": fresh_q,
                "min_questions_required": 1,
                "repetition_allowed": True,
                "can_start_fresh_test": total_q > 0,
                "can_start_revision_test": total_q > 0,
                "completion_percentage": completion_pct,
                "previous_performance": round(perf.average_percentage, 1) if perf else None,
                "tests_count": perf.tests_count if perf else 0,
            }
        )
    return result


@router.get("/public")
def list_subjects_public(db: Session = Depends(get_db)):
    """Public subject metadata for the landing page (no student data exposed)."""
    subjects = (
        db.query(Subject)
        .filter(Subject.class_level == 12, Subject.is_active.is_(True))
        .order_by(Subject.display_order)
        .all()
    )
    q_counts = dict(
        db.query(Question.subject_id, func.count(Question.id))
        .filter(Question.class_level == 12, Question.status == "approved")
        .group_by(Question.subject_id)
        .all()
    )
    return [
        {
            "id": s.id,
            "name": s.name,
            "slug": s.slug,
            "code": s.code,
            "description": s.description,
            "accent_color": s.accent_color,
            "icon_name": s.icon_name,
            "game_name": s.game_name,
            "available_questions": int(q_counts.get(s.id, 0)),
        }
        for s in subjects
    ]


@router.get("/{subject_id}/curriculum")
def get_subject_curriculum(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = db.query(Subject).filter(Subject.id == subject_id, Subject.class_level == 12).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found.")

    chapters = (
        db.query(Chapter)
        .options(joinedload(Chapter.topics))
        .filter(Chapter.subject_id == subject_id, Chapter.is_active.is_(True))
        .order_by(Chapter.chapter_number)
        .all()
    )
    q_by_chap = dict(
        db.query(Question.chapter_id, func.count(Question.id))
        .filter(Question.subject_id == subject_id, Question.status == "approved")
        .group_by(Question.chapter_id)
        .all()
    )
    q_by_topic = dict(
        db.query(Question.topic_id, func.count(Question.id))
        .filter(Question.subject_id == subject_id, Question.status == "approved", Question.topic_id.isnot(None))
        .group_by(Question.topic_id)
        .all()
    )
    att_ids = {
        h.question_id
        for h in db.query(QuestionHistory).filter(QuestionHistory.student_id == current_user.id).all()
    }
    fresh_by_chap: dict[int, int] = {}
    for q_id, c_id in db.query(Question.id, Question.chapter_id).filter(
        Question.subject_id == subject_id, Question.status == "approved"
    ).all():
        if q_id not in att_ids:
            fresh_by_chap[c_id] = fresh_by_chap.get(c_id, 0) + 1

    return {
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "slug": subject.slug,
            "code": subject.code,
            "description": subject.description,
            "accent_color": subject.accent_color,
            "max_board_marks": subject.max_board_marks,
        },
        "chapters": [
            {
                "id": c.id,
                "name": c.name,
                "chapter_number": c.chapter_number,
                "description": c.description,
                "weightage_marks": c.weightage_marks,
                "question_count": int(q_by_chap.get(c.id, 0)),
                "fresh_question_count": int(fresh_by_chap.get(c.id, 0)),
                "topics": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "question_count": int(q_by_topic.get(t.id, 0)),
                    }
                    for t in c.topics
                ],
            }
            for c in chapters
        ],
    }
