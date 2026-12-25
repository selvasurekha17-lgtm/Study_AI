"""Subject-based Formula Challenge Game routes with server-enforced timer and cooldown."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models.curriculum import Subject
from app.models.game import Achievement, GameSession, StudentAchievement
from app.models.user import User
from app.schemas import GameAnswerRequest, StartBrainBreakRequest, StartGameRequest
from app.services.game_service import (
    answer_brain_break,
    finish_game_session,
    get_brain_break_status,
    get_subject_game_status,
    start_brain_break_session,
    start_game_session,
    submit_game_answer,
)

router = APIRouter(prefix="/games", tags=["Formula Challenge Games"])


@router.get("/hub")
def games_hub(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    subjects = (
        db.query(Subject)
        .filter(Subject.class_level == 12, Subject.is_active.is_(True))
        .order_by(Subject.display_order)
        .all()
    )
    statuses = [get_subject_game_status(db, current_user.id, s) for s in subjects]

    history = (
        db.query(GameSession)
        .filter(GameSession.student_id == current_user.id)
        .order_by(GameSession.started_at.desc())
        .limit(12)
        .all()
    )
    subj_map = {s.id: s.name for s in subjects}

    all_achs = db.query(Achievement).all()
    unlocked_map = {
        sa.achievement_id: sa.unlocked_at.isoformat()
        for sa in db.query(StudentAchievement).filter(StudentAchievement.student_id == current_user.id).all()
    }

    return {
        "games": statuses,
        "history": [
            {
                "id": h.id,
                "subject_name": subj_map.get(h.subject_id, ""),
                "game_name": h.game_name,
                "status": h.status,
                "score": h.score,
                "xp_earned": h.xp_earned,
                "questions_answered": h.questions_answered,
                "correct_answers": h.correct_answers,
                "max_streak": h.max_streak,
                "started_at": h.started_at.isoformat() if h.started_at else None,
            }
            for h in history
        ],
        "achievements": [
            {
                "id": a.id,
                "code": a.code,
                "title": a.title,
                "description": a.description,
                "category": a.category,
                "rarity": a.rarity,
                "xp_reward": a.xp_reward,
                "icon_name": a.icon_name,
                "unlocked": a.id in unlocked_map,
                "unlocked_at": unlocked_map.get(a.id),
            }
            for a in all_achs
        ],
    }


@router.post("/start")
def start_game(
    payload: StartGameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return start_game_session(db, current_user.id, payload.subject_id, payload.difficulty)


@router.post("/{session_id}/answer")
def answer_game(
    session_id: int,
    payload: GameAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return submit_game_answer(db, current_user.id, session_id, payload.item_id, payload.answer)


@router.post("/{session_id}/finish")
def finish_game(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return finish_game_session(db, current_user.id, session_id)


# ---- Brain Break - Fun Zone (separate from CBSE subjects) ----
@router.get("/brain-break/hub")
def brain_break_hub(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_brain_break_status(db, current_user.id)


@router.post("/brain-break/start")
def brain_break_start(
    payload: StartBrainBreakRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return start_brain_break_session(
        db,
        current_user.id,
        difficulty=payload.difficulty,
        target_questions=payload.target_questions,
        category=payload.category,
    )


@router.post("/brain-break/{session_id}/answer")
def brain_break_answer(
    session_id: int,
    payload: GameAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return answer_brain_break(db, current_user.id, session_id, payload.item_id, payload.answer)
