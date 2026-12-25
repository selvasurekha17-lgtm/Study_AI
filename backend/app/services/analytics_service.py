"""Performance aggregation, streak tracking, motivational tiers, and trend analytics."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.ai.recommender import regenerate_study_recommendations
from app.models.analytics import QuestionHistory, StudentPerformance
from app.models.curriculum import Chapter, Subject, Topic
from app.models.evaluation import Evaluation
from app.models.exam import Test
from app.models.game import Achievement, StudentAchievement
from app.models.question import Question
from app.models.user import StudentProfile


def get_motivational_tier(percentage: float) -> dict:
    """Return non-overlapping score-range tier, motivational message, and celebration level."""
    pct = max(0.0, min(100.0, round(percentage, 2)))
    if pct <= 25:
        return {
            "range_label": "0–25",
            "message": "Every expert was once a beginner. Start again!",
            "celebration_level": "gentle",
        }
    if pct <= 40:
        return {
            "range_label": "26–40",
            "message": "Small steps today create big achievements tomorrow.",
            "celebration_level": "progress",
        }
    if pct <= 60:
        return {
            "range_label": "41–60",
            "message": "You're getting there. Keep pushing!",
            "celebration_level": "rising_stars",
        }
    if pct <= 80:
        return {
            "range_label": "61–80",
            "message": "Your hard work is beginning to show!",
            "celebration_level": "trophy",
        }
    return {
        "range_label": "81–100",
        "message": "Outstanding! Your dedication is paying off!",
        "celebration_level": "grand_celebration",
    }


def _update_streak(profile: StudentProfile) -> None:
    today = datetime.now(timezone.utc).date()
    today_str = today.isoformat()
    if profile.last_study_date == today_str:
        return
    yesterday_str = (today - timedelta(days=1)).isoformat()
    if profile.last_study_date == yesterday_str:
        profile.current_streak_days += 1
    else:
        profile.current_streak_days = 1
    if profile.current_streak_days > profile.longest_streak_days:
        profile.longest_streak_days = profile.current_streak_days
    profile.last_study_date = today_str


def _upsert_performance_bucket(
    db: Session,
    student_id: int,
    subject_id: int,
    chapter_id: int | None,
    topic_id: int | None,
    marks_obtained: float,
    marks_possible: float,
    attempted_count: int,
    correct_count: int,
    time_seconds: int,
    test_pct: float | None = None,
) -> None:
    perf = (
        db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == student_id,
            StudentPerformance.subject_id == subject_id,
            StudentPerformance.chapter_id == chapter_id,
            StudentPerformance.topic_id == topic_id,
        )
        .first()
    )
    if not perf:
        perf = StudentPerformance(
            student_id=student_id,
            subject_id=subject_id,
            chapter_id=chapter_id,
            topic_id=topic_id,
            tests_count=0,
            questions_attempted=0,
            questions_correct=0,
            total_marks_obtained=0.0,
            total_marks_possible=0.0,
            average_percentage=0.0,
            highest_percentage=0.0,
            total_time_seconds=0,
        )
        db.add(perf)

    prev_avg = perf.average_percentage if perf.tests_count > 0 else None
    perf.tests_count += 1
    perf.questions_attempted += attempted_count
    perf.questions_correct += correct_count
    perf.total_marks_obtained += marks_obtained
    perf.total_marks_possible += marks_possible
    perf.total_time_seconds += time_seconds

    new_avg = (perf.total_marks_obtained / perf.total_marks_possible * 100.0) if perf.total_marks_possible > 0 else 0.0
    perf.average_percentage = round(new_avg, 2)
    sample_pct = test_pct if test_pct is not None else ((marks_obtained / marks_possible * 100.0) if marks_possible > 0 else 0.0)
    perf.highest_percentage = round(max(perf.highest_percentage, sample_pct), 2)
    if prev_avg is not None:
        perf.improvement_percentage = round(sample_pct - prev_avg, 2)


def unlock_achievement(db: Session, student_id: int, code: str) -> Achievement | None:
    ach = db.query(Achievement).filter(Achievement.code == code).first()
    if not ach:
        return None
    exists = (
        db.query(StudentAchievement)
        .filter(
            StudentAchievement.student_id == student_id,
            StudentAchievement.achievement_id == ach.id,
        )
        .first()
    )
    if exists:
        return None
    db.add(StudentAchievement(student_id=student_id, achievement_id=ach.id))
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
    if profile:
        profile.total_xp += ach.xp_reward
    return ach


def record_test_completion(db: Session, test: Test, evaluations: list[Evaluation]) -> list[str]:
    """Update question history, performance buckets, streak, XP, achievements, and recommendations."""
    student_id = test.student_id
    q_ids = [ev.question_id for ev in evaluations]
    questions = {q.id: q for q in db.query(Question).filter(Question.id.in_(q_ids)).all()}

    # Update question history + bucket by chapter & topic
    # Cache in-memory so repeated instances of the same question_id inside one test
    # increment attempt_count cleanly instead of violating UNIQUE(student_id, question_id).
    history_cache: dict[int, QuestionHistory] = {
        h.question_id: h
        for h in db.query(QuestionHistory)
        .filter(
            QuestionHistory.student_id == student_id,
            QuestionHistory.question_id.in_(q_ids),
        )
        .all()
    }
    chapter_buckets: dict[int, dict] = {}
    topic_buckets: dict[tuple[int, int], dict] = {}
    total_correct_q = 0

    for ev in evaluations:
        q = questions.get(ev.question_id)
        if not q:
            continue
        ratio = (ev.awarded_marks / ev.max_marks) if ev.max_marks > 0 else 0.0
        if ev.is_correct:
            total_correct_q += 1

        hist = history_cache.get(q.id)
        if not hist:
            hist = QuestionHistory(
                student_id=student_id,
                question_id=q.id,
                last_test_id=test.id,
                attempt_count=1,
                best_score_ratio=ratio,
                last_score_ratio=ratio,
                ever_correct=ev.is_correct,
            )
            db.add(hist)
            history_cache[q.id] = hist
        else:
            hist.last_test_id = test.id
            hist.attempt_count += 1
            hist.best_score_ratio = max(hist.best_score_ratio, ratio)
            hist.last_score_ratio = ratio
            hist.ever_correct = hist.ever_correct or ev.is_correct
            hist.last_attempted_at = datetime.now(timezone.utc)

        cb = chapter_buckets.setdefault(q.chapter_id, {"obt": 0.0, "max": 0.0, "cnt": 0, "cor": 0})
        cb["obt"] += ev.awarded_marks
        cb["max"] += ev.max_marks
        cb["cnt"] += 1
        cb["cor"] += 1 if ev.is_correct else 0

        if q.topic_id:
            tb = topic_buckets.setdefault((q.chapter_id, q.topic_id), {"obt": 0.0, "max": 0.0, "cnt": 0, "cor": 0})
            tb["obt"] += ev.awarded_marks
            tb["max"] += ev.max_marks
            tb["cnt"] += 1
            tb["cor"] += 1 if ev.is_correct else 0

    # Subject-level bucket
    _upsert_performance_bucket(
        db,
        student_id=student_id,
        subject_id=test.subject_id,
        chapter_id=None,
        topic_id=None,
        marks_obtained=test.obtained_marks,
        marks_possible=test.total_marks,
        attempted_count=len(evaluations),
        correct_count=total_correct_q,
        time_seconds=test.time_taken_seconds,
        test_pct=test.percentage,
    )

    for chap_id, b in chapter_buckets.items():
        _upsert_performance_bucket(
            db,
            student_id=student_id,
            subject_id=test.subject_id,
            chapter_id=chap_id,
            topic_id=None,
            marks_obtained=b["obt"],
            marks_possible=b["max"],
            attempted_count=b["cnt"],
            correct_count=b["cor"],
            time_seconds=0,
        )

    for (chap_id, top_id), b in topic_buckets.items():
        _upsert_performance_bucket(
            db,
            student_id=student_id,
            subject_id=test.subject_id,
            chapter_id=chap_id,
            topic_id=top_id,
            marks_obtained=b["obt"],
            marks_possible=b["max"],
            attempted_count=b["cnt"],
            correct_count=b["cor"],
            time_seconds=0,
        )

    # Update student profile streak & XP
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
    if profile:
        _update_streak(profile)
        profile.total_xp += int(25 + test.percentage * 0.75)

    db.commit()

    # Check achievements
    newly_unlocked: list[str] = []
    completed_tests = (
        db.query(Test).filter(Test.student_id == student_id, Test.status == "evaluated").count()
    )
    if completed_tests >= 1 and unlock_achievement(db, student_id, "first_test"):
        newly_unlocked.append("First Step Completed")
    if completed_tests >= 5 and unlock_achievement(db, student_id, "five_tests"):
        newly_unlocked.append("Consistent Scholar")
    if test.percentage >= 81 and unlock_achievement(db, student_id, "board_topper_81"):
        newly_unlocked.append("Distinction Achiever")
    if test.percentage >= 100 and unlock_achievement(db, student_id, "perfect_score"):
        newly_unlocked.append("Centum Master")
    if profile and profile.current_streak_days >= 3 and unlock_achievement(db, student_id, "streak_3"):
        newly_unlocked.append("3-Day Study Streak")

    db.commit()
    regenerate_study_recommendations(db, student_id)
    return newly_unlocked


def get_dashboard_summary(db: Session, student_id: int) -> dict:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
    tests = (
        db.query(Test)
        .filter(Test.student_id == student_id, Test.status == "evaluated")
        .order_by(Test.submitted_at.desc())
        .all()
    )
    subjects = {s.id: s for s in db.query(Subject).filter(Subject.is_active.is_(True)).all()}

    total_tests = len(tests)
    avg_score = round(sum(t.percentage for t in tests) / total_tests, 1) if total_tests > 0 else 0.0
    highest_score = round(max((t.percentage for t in tests), default=0.0), 1)

    total_q_bank = db.query(Question).filter(Question.class_level == 12, Question.status == "approved").count()
    attempted_q = db.query(QuestionHistory).filter(QuestionHistory.student_id == student_id).count()
    overall_progress = round((attempted_q / total_q_bank * 100.0), 1) if total_q_bank > 0 else 0.0

    subj_perfs = (
        db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == student_id,
            StudentPerformance.chapter_id.is_(None),
            StudentPerformance.topic_id.is_(None),
        )
        .all()
    )
    perf_items = [
        {
            "subject_id": p.subject_id,
            "subject_name": subjects[p.subject_id].name,
            "average_percentage": round(p.average_percentage, 1),
            "highest_percentage": round(p.highest_percentage, 1),
            "tests_count": p.tests_count,
            "improvement_percentage": p.improvement_percentage,
            "accent_color": subjects[p.subject_id].accent_color,
        }
        for p in subj_perfs
        if p.subject_id in subjects
    ]

    weakest = sorted(perf_items, key=lambda x: x["average_percentage"])[:3]
    strongest = sorted(perf_items, key=lambda x: x["average_percentage"], reverse=True)[:3]

    # Recommend next test
    recommended_next = None
    if weakest:
        w = weakest[0]
        recommended_next = {
            "subject_id": w["subject_id"],
            "subject_name": w["subject_name"],
            "reason": f"Lowest recorded average ({w['average_percentage']}%). A focused revision test can boost your score quickly.",
            "attempt_mode": "revision" if w["average_percentage"] < 70 else "fresh",
        }
    elif subjects:
        first_s = sorted(subjects.values(), key=lambda s: s.display_order)[0]
        recommended_next = {
            "subject_id": first_s.id,
            "subject_name": first_s.name,
            "reason": f"Begin your CBSE Class 12 preparation with a diagnostic test in {first_s.name}.",
            "attempt_mode": "fresh",
        }

    recent_tests = [
        {
            "id": t.id,
            "title": t.title,
            "subject_id": t.subject_id,
            "subject_name": subjects[t.subject_id].name if t.subject_id in subjects else "Unknown",
            "obtained_marks": t.obtained_marks,
            "total_marks": t.total_marks,
            "percentage": round(t.percentage, 1),
            "submitted_at": t.submitted_at.isoformat() if t.submitted_at else None,
            "attempt_mode": t.attempt_mode,
        }
        for t in tests[:6]
    ]

    return {
        "total_tests_attended": total_tests,
        "average_score": avg_score,
        "highest_score": highest_score,
        "current_streak_days": profile.current_streak_days if profile else 0,
        "total_xp": profile.total_xp if profile else 0,
        "overall_progress_pct": overall_progress,
        "questions_attempted": attempted_q,
        "total_questions_available": total_q_bank,
        "recent_tests": recent_tests,
        "subject_performance": perf_items,
        "weakest_subjects": weakest,
        "strongest_subjects": strongest,
        "recommended_next_test": recommended_next,
    }


def get_full_analytics(db: Session, student_id: int) -> dict:
    subjects = {s.id: s for s in db.query(Subject).all()}
    chapters = {c.id: c for c in db.query(Chapter).all()}
    topics = {t.id: t for t in db.query(Topic).all()}

    tests = (
        db.query(Test)
        .filter(Test.student_id == student_id, Test.status == "evaluated")
        .order_by(Test.submitted_at.asc())
        .all()
    )

    trend_series = [
        {
            "test_id": t.id,
            "label": f"T{idx + 1}",
            "title": t.title,
            "subject_name": subjects[t.subject_id].name if t.subject_id in subjects else "Unknown",
            "subject_id": t.subject_id,
            "percentage": round(t.percentage, 1),
            "difficulty": t.difficulty,
            "time_taken_seconds": t.time_taken_seconds,
            "date": t.submitted_at.strftime("%Y-%m-%d") if t.submitted_at else "",
        }
        for idx, t in enumerate(tests)
    ]

    # Per-subject trend verdict (only claim improvement with >= 2 tests in same subject!)
    by_subj: dict[int, list[Test]] = {}
    for t in tests:
        by_subj.setdefault(t.subject_id, []).append(t)

    subject_trends = []
    for sid, stests in by_subj.items():
        s = subjects.get(sid)
        if not s:
            continue
        if len(stests) >= 2:
            delta = round(stests[-1].percentage - stests[0].percentage, 1)
            verdict = "improving" if delta > 2 else ("declining" if delta < -2 else "steady")
        else:
            delta = None
            verdict = "insufficient_data"
        subject_trends.append(
            {
                "subject_id": sid,
                "subject_name": s.name,
                "attempts": len(stests),
                "latest_percentage": round(stests[-1].percentage, 1),
                "average_percentage": round(sum(x.percentage for x in stests) / len(stests), 1),
                "delta_percentage": delta,
                "verdict": verdict,
                "accent_color": s.accent_color,
            }
        )

    chapter_perfs = (
        db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == student_id,
            StudentPerformance.chapter_id.isnot(None),
            StudentPerformance.topic_id.is_(None),
        )
        .all()
    )
    chapter_breakdown = [
        {
            "subject_id": p.subject_id,
            "subject_name": subjects[p.subject_id].name if p.subject_id in subjects else "",
            "chapter_id": p.chapter_id,
            "chapter_name": chapters[p.chapter_id].name if p.chapter_id in chapters else "",
            "average_percentage": round(p.average_percentage, 1),
            "questions_attempted": p.questions_attempted,
            "questions_correct": p.questions_correct,
            "improvement_percentage": p.improvement_percentage,
        }
        for p in chapter_perfs
    ]

    topic_perfs = (
        db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == student_id,
            StudentPerformance.topic_id.isnot(None),
        )
        .order_by(StudentPerformance.average_percentage.asc())
        .all()
    )
    topic_breakdown = [
        {
            "subject_name": subjects[p.subject_id].name if p.subject_id in subjects else "",
            "chapter_name": chapters[p.chapter_id].name if p.chapter_id in chapters else "",
            "topic_name": topics[p.topic_id].name if p.topic_id in topics else "",
            "accuracy_pct": round(p.average_percentage, 1),
            "questions_attempted": p.questions_attempted,
            "questions_correct": p.questions_correct,
        }
        for p in topic_perfs
    ]

    repeated_mistakes = (
        db.query(QuestionHistory, Question)
        .join(Question, Question.id == QuestionHistory.question_id)
        .filter(
            QuestionHistory.student_id == student_id,
            QuestionHistory.attempt_count >= 2,
            QuestionHistory.last_score_ratio < 0.7,
        )
        .limit(10)
        .all()
    )
    mistakes_list = [
        {
            "question_id": q.id,
            "question_text": q.question_text[:180],
            "subject_name": subjects[q.subject_id].name if q.subject_id in subjects else "",
            "chapter_name": chapters[q.chapter_id].name if q.chapter_id in chapters else "",
            "attempt_count": h.attempt_count,
            "last_score_pct": round(h.last_score_ratio * 100, 1),
        }
        for h, q in repeated_mistakes
    ]

    total_correct_q = sum(p.questions_correct for p in chapter_perfs)
    total_attempted_q = sum(p.questions_attempted for p in chapter_perfs)
    total_time = sum(t.time_taken_seconds for t in tests)

    return {
        "total_tests": len(tests),
        "total_questions_attempted": total_attempted_q,
        "total_questions_correct": total_correct_q,
        "total_questions_incorrect": max(0, total_attempted_q - total_correct_q),
        "total_time_seconds": total_time,
        "trend_series": trend_series,
        "subject_trends": subject_trends,
        "chapter_breakdown": chapter_breakdown,
        "topic_breakdown": topic_breakdown,
        "weak_areas": [c for c in chapter_breakdown if c["average_percentage"] < 60],
        "strong_areas": [c for c in chapter_breakdown if c["average_percentage"] >= 75],
        "repeated_mistakes": mistakes_list,
    }
