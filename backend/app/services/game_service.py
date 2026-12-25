"""Subject-based Formula Challenge Games & Brain Break - Fun Zone service.

Guarantees:
- Server-enforced 5-minute sprint timer & 1-hour cooldown for subject-based games.
- Per-student cross-session unseen-question preference (StudentGameItemSeen).
- Strict within-session repeat prevention (`served_item_ids`).
- Normalized SHA-256 fingerprint + Jaccard near-duplicate prevention.
- Real Gemini question generation when unseen pool runs out (validated & cached in DB).
- Completely separate Brain Break - Fun Zone game mode unrelated to CBSE subjects.
"""

from __future__ import annotations

import json
import logging
import random
import re
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.ai.llm_provider import sanitize_error_text
from app.config import settings
from app.models.curriculum import Subject
from app.models.game import GameItem, GameSession
from app.models.game_ext import (
    BrainBreakItem,
    BrainBreakSession,
    GameItemMeta,
    StudentBrainBreakSeen,
    StudentGameItemSeen,
)
from app.models.user import StudentProfile
from app.seed.expanded_games import compute_fingerprint, is_near_duplicate
from app.services.analytics_service import unlock_achievement

logger = logging.getLogger(__name__)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_json_array(text: str) -> list[dict] | None:
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list):
            return parsed["questions"]
    except Exception:
        m = re.search(r"\[[\s\S]*\]", text or "")
        if m:
            try:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return None
    return None


def _generate_subject_items_with_gemini(
    db: Session, subject: Subject, difficulty: int, existing_prompts: list[str], count: int = 5
) -> list[GameItem]:
    """Generate, validate, deduplicate, and cache fresh subject game items via Gemini."""
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        return []
    model = (settings.GEMINI_MODEL or "gemini-2.5-flash").strip()
    diff_label = {1: "Easy", 2: "Medium", 3: "Hard"}.get(difficulty, "Medium")

    prompt = (
        f"Generate {count} UNIQUE, engaging, general-understanding questions related to {subject.name} "
        f"(everyday life applications, reasoning, puzzles, real-world logic — NOT textbook copy-paste). "
        f"Difficulty: {diff_label}.\n"
        f"Mix formats from: mcq, true_false, fill_blank, scenario, logic.\n"
        f"Do NOT repeat or closely reword any of these topics/questions:\n"
        + "\n".join(f"- {p[:120]}" for p in existing_prompts[-20:])
        + '\n\nReturn ONLY a JSON array of objects with exact keys:\n'
        '[{"category": str, "question_format": "mcq"|"true_false"|"fill_blank"|"logic"|"scenario", '
        '"prompt": str, "options": [str], "correct_answer": str, "explanation": str, "difficulty": 1|2|3}]\n'
        "Ensure correct_answer matches one item inside options verbatim."
    )

    try:
        resp = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
            },
            timeout=min(20.0, settings.AI_API_TIMEOUT_SECONDS),
        )
        if resp.status_code >= 400:
            logger.warning("Gemini game gen HTTP %s for %s", resp.status_code, subject.name)
            return []
        body = resp.json()
        parts = (body.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        raw_items = _extract_json_array(text) or []
    except Exception as exc:
        logger.warning("Gemini game gen error: %s", sanitize_error_text(str(exc), [api_key]))
        return []

    existing_fps = {m.fingerprint for m in db.query(GameItemMeta.fingerprint).all()}
    known_prompts = list(existing_prompts)
    created: list[GameItem] = []

    for row in raw_items:
        if not isinstance(row, dict):
            continue
        p_text = str(row.get("prompt", "")).strip()
        options = row.get("options")
        correct = str(row.get("correct_answer", "")).strip()
        if not p_text or not isinstance(options, list) or len(options) < 2 or not correct:
            continue
        clean_opts = [str(o).strip() for o in options if str(o).strip()]
        if correct not in clean_opts:
            continue
        fp = compute_fingerprint(p_text)
        if fp in existing_fps or is_near_duplicate(p_text, known_prompts):
            continue

        d_val = row.get("difficulty", difficulty)
        try:
            d_int = max(1, min(3, int(d_val)))
        except Exception:
            d_int = max(1, min(3, difficulty or 2))

        g = GameItem(
            subject_id=subject.id,
            game_name=subject.game_name,
            category=str(row.get("category", "reasoning"))[:60],
            prompt=p_text,
            options=clean_opts,
            correct_answer=correct,
            explanation=str(row.get("explanation", "")).strip(),
            difficulty=d_int,
            is_demo=False,
        )
        db.add(g)
        db.flush()
        db.add(
            GameItemMeta(
                game_item_id=g.id,
                subject_id=subject.id,
                fingerprint=fp,
                question_format=str(row.get("question_format", "mcq"))[:30],
                source="gemini",
            )
        )
        existing_fps.add(fp)
        known_prompts.append(p_text)
        created.append(g)

    if created:
        db.commit()
    return created


def _record_seen_item(db: Session, student_id: int, item_id: int, session_id: int) -> None:
    existing = (
        db.query(StudentGameItemSeen)
        .filter(
            StudentGameItemSeen.student_id == student_id,
            StudentGameItemSeen.game_item_id == item_id,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if existing:
        existing.seen_at = now
        existing.session_id = session_id
    else:
        db.add(
            StudentGameItemSeen(
                student_id=student_id,
                game_item_id=item_id,
                session_id=session_id,
                seen_at=now,
            )
        )


def get_subject_game_status(db: Session, student_id: int, subject: Subject) -> dict:
    now = datetime.now(timezone.utc)
    all_items = db.query(GameItem.id, GameItem.difficulty).filter(GameItem.subject_id == subject.id).all()
    item_count = len(all_items)
    seen_ids = {
        r[0]
        for r in db.query(StudentGameItemSeen.game_item_id)
        .join(GameItem, GameItem.id == StudentGameItemSeen.game_item_id)
        .filter(
            StudentGameItemSeen.student_id == student_id,
            GameItem.subject_id == subject.id,
        )
        .all()
    }
    unseen_count = max(0, item_count - len(seen_ids))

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
        "unseen_items": unseen_count,
        "difficulty_counts": {
            "easy": sum(1 for _, d in all_items if d == 1),
            "medium": sum(1 for _, d in all_items if d == 2),
            "hard": sum(1 for _, d in all_items if d == 3),
        },
        "is_locked": cooldown_remaining > 0,
        "cooldown_remaining_seconds": cooldown_remaining,
        "cooldown_until": cooldown_until_iso,
        "active_session_id": active.id if active else None,
        "active_remaining_seconds": active_remaining,
        "session_duration_seconds": settings.GAME_SESSION_DURATION_SECONDS,
        "cooldown_duration_seconds": settings.GAME_COOLDOWN_SECONDS,
    }


def _pick_next_item(
    db: Session, session: GameSession, preferred_difficulty: int | None = None
) -> GameItem | None:
    served = set(session.served_item_ids or [])
    all_items = db.query(GameItem).filter(GameItem.subject_id == session.subject_id).all()
    if not all_items:
        return None

    # Fetch this student's historically seen item IDs (ordered oldest-first for fallback)
    seen_rows = (
        db.query(StudentGameItemSeen.game_item_id, StudentGameItemSeen.seen_at)
        .filter(StudentGameItemSeen.student_id == session.student_id)
        .order_by(StudentGameItemSeen.seen_at.asc())
        .all()
    )
    ever_seen = {r[0] for r in seen_rows}
    oldest_order = [r[0] for r in seen_rows]

    target_diff = preferred_difficulty or session.current_difficulty

    # Priority 1: never seen by this student + not served in this session + matching difficulty
    not_served = [i for i in all_items if i.id not in served]
    p1 = [i for i in not_served if i.id not in ever_seen and i.difficulty == target_diff]
    # Priority 2: never seen by this student + not served in this session + any difficulty
    p2 = [i for i in not_served if i.id not in ever_seen]

    # If the student has exhausted all unseen items across the subject, try generating fresh Gemini ones!
    if not p2:
        subject = db.query(Subject).filter(Subject.id == session.subject_id).first()
        if subject and (settings.GEMINI_API_KEY or "").strip():
            fresh = _generate_subject_items_with_gemini(
                db, subject, target_diff, [i.prompt for i in all_items], count=5
            )
            if fresh:
                p2 = fresh

    rng = random.SystemRandom()
    if p1:
        item = rng.choice(p1)
    elif p2:
        item = rng.choice(p2)
    elif not_served:
        # Priority 3: least recently seen items from previous sessions (avoid immediate repeats)
        rank = {item_id: idx for idx, item_id in enumerate(oldest_order)}
        not_served_sorted = sorted(not_served, key=lambda x: rank.get(x.id, -1))
        top_slice = not_served_sorted[: max(1, min(5, len(not_served_sorted)))]
        item = rng.choice(top_slice)
    else:
        # Entire subject pool was served inside this single 5-minute sprint; shuffle cleanly
        session.served_item_ids = []
        item = rng.choice(all_items)

    new_served = list(session.served_item_ids or [])
    new_served.append(item.id)
    session.served_item_ids = new_served
    _record_seen_item(db, session.student_id, item.id, session.id)
    return item


def _serialize_item(db: Session, item: GameItem | None) -> dict | None:
    if not item:
        return None
    meta = db.query(GameItemMeta).filter(GameItemMeta.game_item_id == item.id).first()
    opts = list(item.options or [])
    rng = random.SystemRandom()
    # Shuffle options cleanly for MCQ/logic/scenario (keep True/False ordered)
    if len(opts) > 2 and set(o.lower() for o in opts) != {"true", "false"}:
        rng.shuffle(opts)
    return {
        "id": item.id,
        "category": item.category,
        "question_format": meta.question_format if meta else "mcq",
        "source": meta.source if meta else "curated",
        "prompt": item.prompt,
        "options": opts,
        "difficulty": item.difficulty,
    }


def start_game_session(
    db: Session, student_id: int, subject_id: int, difficulty: int = 1
) -> dict:
    subject = db.query(Subject).filter(Subject.id == subject_id, Subject.is_active.is_(True)).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found.")

    state = get_subject_game_status(db, student_id, subject)
    if state["available_items"] == 0:
        raise HTTPException(
            status_code=404,
            detail=f"{subject.game_name} has no challenges loaded yet.",
        )

    start_diff = max(1, min(3, int(difficulty or 1)))
    if state["active_session_id"]:
        session = db.query(GameSession).filter(GameSession.id == state["active_session_id"]).first()
        item = _pick_next_item(db, session, preferred_difficulty=session.current_difficulty)
        db.commit()
        db.refresh(session)
        return _serialize_game_state(db, session, item, subject)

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
        current_difficulty=start_diff,
        served_item_ids=[],
    )
    db.add(session)
    db.flush()
    item = _pick_next_item(db, session, preferred_difficulty=start_diff)
    db.commit()
    db.refresh(session)
    return _serialize_game_state(db, session, item, subject)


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
        "next_item": _serialize_item(db, next_item),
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
    started = _as_utc(session.started_at)
    finished = _as_utc(session.finished_at)
    elapsed = max(0, int((finished - started).total_seconds())) if (started and finished) else 0
    incorrect = max(0, session.questions_answered - session.correct_answers)
    accuracy = round((session.correct_answers / session.questions_answered) * 100.0, 1) if session.questions_answered > 0 else 0.0
    return {
        "session_id": session.id,
        "game_name": session.game_name,
        "status": session.status,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "questions_answered": session.questions_answered,
        "correct_answers": session.correct_answers,
        "incorrect_answers": incorrect,
        "accuracy_pct": accuracy,
        "time_taken_seconds": elapsed,
        "max_streak": session.max_streak,
        "cooldown_until": cd.isoformat() if cd else None,
        "cooldown_seconds": settings.GAME_COOLDOWN_SECONDS,
        "newly_unlocked_achievements": unlocked,
    }


def _serialize_game_state(
    db: Session, session: GameSession, item: GameItem | None, subject: Subject
) -> dict:
    now = datetime.now(timezone.utc)
    ends_at = _as_utc(session.ends_at) or now
    remaining = max(0, int((ends_at - now).total_seconds()))
    total_pool = db.query(GameItem).filter(GameItem.subject_id == subject.id).count()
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
        "total_pool_size": total_pool,
        "current_item": _serialize_item(db, item),
    }


# ==============================================================================
# BRAIN BREAK - FUN ZONE (Completely unrelated to CBSE academic subjects!)
# ==============================================================================

def get_brain_break_status(db: Session, student_id: int) -> dict:
    total = db.query(BrainBreakItem).count()
    seen = (
        db.query(StudentBrainBreakSeen)
        .filter(StudentBrainBreakSeen.student_id == student_id)
        .count()
    )
    sessions = (
        db.query(BrainBreakSession)
        .filter(BrainBreakSession.student_id == student_id)
        .order_by(BrainBreakSession.started_at.desc())
        .limit(10)
        .all()
    )
    cats = sorted({r[0] for r in db.query(BrainBreakItem.category).all()})
    best = max((s.score for s in sessions), default=0)
    return {
        "name": "Brain Break – Fun Zone",
        "total_items": total,
        "unseen_items": max(0, total - seen),
        "categories": cats,
        "best_score": best,
        "completed_sessions": sum(1 for s in sessions if s.status == "completed"),
        "history": [
            {
                "id": s.id,
                "difficulty": s.difficulty,
                "score": s.score,
                "xp_earned": s.xp_earned,
                "questions_answered": s.questions_answered,
                "correct_answers": s.correct_answers,
                "max_streak": s.max_streak,
                "status": s.status,
                "started_at": s.started_at.isoformat() if s.started_at else None,
            }
            for s in sessions
        ],
    }


def _pick_next_bb_item(
    db: Session, session: BrainBreakSession, category: str | None = None
) -> BrainBreakItem | None:
    served = set(session.served_item_ids or [])
    q = db.query(BrainBreakItem)
    if session.difficulty in (1, 2, 3):
        filtered = q.filter(BrainBreakItem.difficulty == session.difficulty).all()
    else:
        filtered = q.all()
    if category:
        cat_match = [i for i in filtered if i.category == category]
        if cat_match:
            filtered = cat_match
    if not filtered:
        filtered = q.all()
    if not filtered:
        return None

    seen_rows = (
        db.query(StudentBrainBreakSeen.item_id, StudentBrainBreakSeen.seen_at)
        .filter(StudentBrainBreakSeen.student_id == session.student_id)
        .order_by(StudentBrainBreakSeen.seen_at.asc())
        .all()
    )
    seen_ids = {r[0] for r in seen_rows}
    oldest_order = {r[0]: idx for idx, r in enumerate(seen_rows)}

    not_served = [i for i in filtered if i.id not in served]
    unseen = [i for i in not_served if i.id not in seen_ids]
    rng = random.SystemRandom()

    if unseen:
        item = rng.choice(unseen)
    elif not_served:
        ranked = sorted(not_served, key=lambda x: oldest_order.get(x.id, -1))
        item = rng.choice(ranked[: max(1, min(5, len(ranked)))])
    else:
        all_items = q.all()
        remaining = [i for i in all_items if i.id not in served]
        if not remaining:
            session.served_item_ids = []
            remaining = all_items
        item = rng.choice(remaining)

    new_served = list(session.served_item_ids or [])
    new_served.append(item.id)
    session.served_item_ids = new_served

    existing_seen = (
        db.query(StudentBrainBreakSeen)
        .filter(
            StudentBrainBreakSeen.student_id == session.student_id,
            StudentBrainBreakSeen.item_id == item.id,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if existing_seen:
        existing_seen.seen_at = now
    else:
        db.add(
            StudentBrainBreakSeen(
                student_id=session.student_id, item_id=item.id, seen_at=now
            )
        )
    return item


def _serialize_bb_item(item: BrainBreakItem | None) -> dict | None:
    if not item:
        return None
    opts = list(item.options or [])
    if len(opts) > 2 and set(o.lower() for o in opts) != {"true", "false"}:
        random.SystemRandom().shuffle(opts)
    return {
        "id": item.id,
        "category": item.category,
        "question_format": item.question_format,
        "difficulty": item.difficulty,
        "prompt": item.prompt,
        "options": opts,
    }


def start_brain_break_session(
    db: Session,
    student_id: int,
    difficulty: int = 0,
    target_questions: int = 10,
    category: str | None = None,
) -> dict:
    diff = difficulty if difficulty in (0, 1, 2, 3) else 0
    count = max(5, min(20, int(target_questions or 10)))
    session = BrainBreakSession(
        student_id=student_id,
        difficulty=diff,
        target_questions=count,
        status="active",
        served_item_ids=[],
    )
    db.add(session)
    db.flush()
    item = _pick_next_bb_item(db, session, category=category)
    if not item:
        raise HTTPException(status_code=404, detail="Brain Break puzzles are not loaded yet.")
    db.commit()
    db.refresh(session)
    return {
        "session_id": session.id,
        "status": session.status,
        "difficulty": session.difficulty,
        "target_questions": session.target_questions,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "questions_answered": session.questions_answered,
        "correct_answers": session.correct_answers,
        "streak": session.current_streak,
        "current_item": _serialize_bb_item(item),
    }


def answer_brain_break(
    db: Session, student_id: int, session_id: int, item_id: int, answer: str
) -> dict:
    session = (
        db.query(BrainBreakSession)
        .filter(
            BrainBreakSession.id == session_id,
            BrainBreakSession.student_id == student_id,
        )
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Brain Break session not found.")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="This Brain Break session is already completed.")

    item = db.query(BrainBreakItem).filter(BrainBreakItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Brain Break puzzle not found.")

    is_correct = answer.strip().lower() == item.correct_answer.strip().lower()
    session.questions_answered += 1
    if is_correct:
        session.correct_answers += 1
        session.current_streak += 1
        session.max_streak = max(session.max_streak, session.current_streak)
        pts = 10 * item.difficulty + min(10, session.current_streak * 2)
        session.score += pts
        session.xp_earned += max(5, pts // 3)
    else:
        session.current_streak = 0

    completed = session.questions_answered >= session.target_questions
    next_item = None
    if completed:
        session.status = "completed"
        session.finished_at = datetime.now(timezone.utc)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
        if profile:
            profile.total_xp += session.xp_earned
    else:
        next_item = _pick_next_bb_item(db, session)

    db.commit()
    db.refresh(session)
    started = _as_utc(session.started_at)
    finished = _as_utc(session.finished_at)
    elapsed = max(0, int((finished - started).total_seconds())) if (started and finished) else 0
    incorrect = max(0, session.questions_answered - session.correct_answers)
    accuracy = round((session.correct_answers / session.questions_answered) * 100.0, 1) if session.questions_answered > 0 else 0.0
    return {
        "session_status": session.status,
        "is_correct": is_correct,
        "correct_answer": item.correct_answer,
        "explanation": item.explanation,
        "score": session.score,
        "xp_earned": session.xp_earned,
        "streak": session.current_streak,
        "max_streak": session.max_streak,
        "questions_answered": session.questions_answered,
        "correct_answers": session.correct_answers,
        "incorrect_answers": incorrect,
        "accuracy_pct": accuracy,
        "time_taken_seconds": elapsed,
        "target_questions": session.target_questions,
        "next_item": _serialize_bb_item(next_item),
    }
