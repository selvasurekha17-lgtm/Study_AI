"""Subject-based Formula Challenge Games with server-enforced 5-min timer & 1-hour cooldown."""

import random
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models.curriculum import Subject
from app.models.game import GameItem, GameSession
from app.models.user import StudentProfile
from app.services.analytics_service import unlock_achievement


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_subject_game_status(db: Session, student_id: int, subject: Subject) -> dict:
    now = datetime.now(timezone.utc)
    item_count = db.query(GameItem).filter(GameItem.subject_id == subject.id).count()

    # Check if there is an active session that may have expired
    active = (
        db.query(GameSession)
        .filter(
            GameSession.student_id == student_id,
            GameSession.subject_id == subject.id,
            GameSession.status == "active",
        )
        .order_by(GameSession.started_at.desc())
        .first()
    )
    if active:
        ends_at = _as_utc(active.ends_at)
        if ends_at and now >= ends_at:
            active.status = "expired"
            active.finished_at = ends_at
            active.cooldown_until = ends_at + timedelta(seconds=settings.GAME_COOLDOWN_SECONDS)
            db.commit()
            active = None

    latest_locked = (
        db.query(GameSession)
        .filter(
            GameSession.student_id == student_id,
            GameSession.subject_id == subject.id,
            GameSession.cooldown_until.isnot(None),
        )
        .order_by(GameSession.cooldown_until.desc())
        .first()
    )
    cooldown_remaining = 0
    cooldown_until_iso = None
    if latest_locked:
        cd = _as_utc(latest_locked.cooldown_until)
        if cd and cd > now:
            cooldown_remaining = int((cd - now).total_seconds())
            cooldown_until_iso = cd.isoformat()

    active_remaining = 0
    if active:
        ends = _as_utc(active.ends_at)
        active_remaining = max(0, int((ends - now).total_seconds())) if ends else 0

    return {
        "subject_id": subject.id,
        "subject_name": subject.name,
        "game_name": subject.game_name,
        "accent_color": subject.accent_color,
        "available_items": item_count,
        "is_locked": cooldown_remaining > 0,
        "cooldown_remaining_seconds": cooldown_remaining,
        "cooldown_until": cooldown_until_iso,
        "active_session_id": active.id if active else None,
        "active_remaining_seconds": active_remaining,
        "session_duration_seconds": settings.GAME_SESSION_DURATION_SECONDS,
        "cooldown_duration_seconds": settings.GAME_COOLDOWN_SECONDS,
    }


def _pick_next_item(db: Session, session: GameSession) -> GameItem | None:
    served = set(session.served_item_ids or [])
    candidates = (
        db.query(GameItem)
        .filter(
            GameItem.subject_id == session.subject_id,
            GameItem.difficulty == session.current_difficulty,
        )
        .all()
    )
    unseen = [c for c in candidates if c.id not in served]
    if not unseen:
        # Broaden difficulty if current bucket exhausted
        all_items = db.query(GameItem).filter(GameItem.subject_id == session.subject_id).all()
        unseen = [c for c in all_items if c.id not in served]
    if not unseen:
        # Recycle cleanly if student answered every item inside the 5-minute sprint
        all_items = db.query(GameItem).filter(GameItem.subject_id == session.subject_id).all()
        if not all_items:
            return None
        session.served_item_ids = []
        unseen = all_items
    rng = random.SystemRandom()
    item = rng.choice(unseen)
    new_served = list(session.served_item_ids or [])
    new_served.append(item.id)
    session.served_item_ids = new_served
    return item


def start_game_session(db: Session, student_id: int, subject_id: int) -> dict:
    subject = db.query(Subject).filter(Subject.id == subject_id, Subject.is_active.is_(True)).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found.")

    state = get_subject_game_status(db, student_id, subject)
    if state["available_items"] == 0:
        raise HTTPException(
            status_code=404,
            detail=f"{subject.game_name} has no formula challenges loaded yet.",
        )

    if state["active_session_id"]:
        session = db.query(GameSession).filter(GameSession.id == state["active_session_id"]).first()
        item = _pick_next_item(db, session)
        db.commit()
        db.refresh(session)
        return _serialize_game_state(session, item, subject)

    if state["is_locked"]:
        mins = max(1, state["cooldown_remaining_seconds"] // 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"{subject.game_name} is on a 1-hour cooldown. Please return in ~{mins} minute(s).",
        )

    now = datetime.now(timezone.utc)
    ends_at = now + timedelta(seconds=settings.GAME_SESSION_DURATION_SECONDS)
    session = GameSession(
        student_id=student_id,
        subject_id=subject.id,
        game_name=subject.game_name,
        status="active",
        started_at=now,
        ends_at=ends_at,
        current_difficulty=1,
        served_item_ids=[],
    )
    db.add(session)
    db.flush()
    item = _pick_next_item(db, session)
    db.commit()
    db.refresh(session)
    return _serialize_game_state(session, item, subject)


def _finalize_session(db: Session, session: GameSession, status_label: str = "completed") -> list[str]:
    now = datetime.now(timezone.utc)
    ends_at = _as_utc(session.ends_at) or now
    finish_time = min(now, ends_at)
    if session.status == "active":
        session.status = status_label
        session.finished_at = finish_time
        session.cooldown_until = finish_time + timedelta(seconds=settings.GAME_COOLDOWN_SECONDS)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == session.student_id).first()
        if profile:
            profile.total_xp += session.xp_earned
        db.commit()

    unlocked = []
    if unlock_achievement(db, session.student_id, "first_game"):
        unlocked.append("Formula Challenger")
    if session.score >= 100 and unlock_achievement(db, session.student_id, "game_score_100"):
        unlocked.append("Speed Scholar")
    db.commit()
    return unlocked


def submit_game_answer(
    db: Session, student_id: int, session_id: int, item_id: int, answer: str
) -> dict:
    session = (
        db.query(GameSession)
        .filter(GameSession.id == session_id, GameSession.student_id == student_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Game session not found.")

    subject = db.query(Subject).filter(Subject.id == session.subject_id).first()
    now = datetime.now(timezone.utc)
    ends_at = _as_utc(session.ends_at)

    if session.status != "active" or (ends_at and now >= ends_at):
        unlocked = _finalize_session(db, session, "expired")
        return {
            "session_status": session.status,
            "is_correct": False,
            "correct_answer": "",
            "explanation": "Time's up! Your 5-minute session has ended and a 1-hour cooldown has started.",
            "score": session.score,
            "xp_earned": session.xp_earned,
            "streak": session.current_streak,
            "difficulty": session.current_difficulty,
            "remaining_seconds": 0,
            "cooldown_until": _as_utc(session.cooldown_until).isoformat() if session.cooldown_until else None,
            "next_item": None,
            "newly_unlocked_achievements": unlocked,
        }

    item = db.query(GameItem).filter(GameItem.id == item_id, GameItem.subject_id == session.subject_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Challenge item not found.")

    is_correct = answer.strip().lower() == item.correct_answer.strip().lower()
    session.questions_answered += 1
    if is_correct:
        session.correct_answers += 1
        session.current_streak += 1
        session.max_streak = max(session.max_streak, session.current_streak)
        pts = 10 * session.current_difficulty + min(15, session.current_streak * 2)
        session.score += pts
        session.xp_earned += max(8, pts // 2)
        if session.current_streak >= 2 and session.current_difficulty < 3:
            session.current_difficulty += 1
    else:
        session.current_streak = 0
        if session.current_difficulty > 1:
            session.current_difficulty -= 1

    next_item = _pick_next_item(db, session)
    db.commit()
    db.refresh(session)

    remaining = max(0, int((ends_at - now).total_seconds())) if ends_at else 0
    return {
        "session_status": session.status,
        "is_correct": is_correct,
        "correct_answer": item.correct_answer,
        "explanation": item.explanation,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "streak": session.current_streak,
        "difficulty": session.current_difficulty,
        "remaining_seconds": remaining,
        "cooldown_until": None,
        "next_item": {
            "id": next_item.id,
            "category": next_item.category,
            "prompt": next_item.prompt,
            "options": next_item.options,
            "difficulty": next_item.difficulty,
        }
        if next_item
        else None,
        "game_name": subject.game_name if subject else session.game_name,
        "newly_unlocked_achievements": [],
    }


def finish_game_session(db: Session, student_id: int, session_id: int) -> dict:
    session = (
        db.query(GameSession)
        .filter(GameSession.id == session_id, GameSession.student_id == student_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Game session not found.")
    unlocked = _finalize_session(db, session, "completed")
    cd = _as_utc(session.cooldown_until)
    return {
        "session_id": session.id,
        "game_name": session.game_name,
        "status": session.status,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "questions_answered": session.questions_answered,
        "correct_answers": session.correct_answers,
        "max_streak": session.max_streak,
        "cooldown_until": cd.isoformat() if cd else None,
        "cooldown_seconds": settings.GAME_COOLDOWN_SECONDS,
        "newly_unlocked_achievements": unlocked,
    }


def _serialize_game_state(session: GameSession, item: GameItem | None, subject: Subject) -> dict:
    now = datetime.now(timezone.utc)
    ends_at = _as_utc(session.ends_at) or now
    remaining = max(0, int((ends_at - now).total_seconds()))
    return {
        "session_id": session.id,
        "subject_id": subject.id,
        "subject_name": subject.name,
        "game_name": subject.game_name,
        "accent_color": subject.accent_color,
        "status": session.status,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "questions_answered": session.questions_answered,
        "correct_answers": session.correct_answers,
        "streak": session.current_streak,
        "difficulty": session.current_difficulty,
        "remaining_seconds": remaining,
        "ends_at": ends_at.isoformat(),
        "current_item": {
            "id": item.id,
            "category": item.category,
            "prompt": item.prompt,
            "options": item.options,
            "difficulty": item.difficulty,
        }
        if item
        else None,
    }
