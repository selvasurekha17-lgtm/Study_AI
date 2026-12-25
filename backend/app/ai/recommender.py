"""Personalized weak-topic identification and weekly study plan generator."""

from sqlalchemy.orm import Session

from app.models.analytics import StudentPerformance, StudyRecommendation
from app.models.curriculum import Chapter, Subject, Topic
from app.models.user import StudentProfile

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _infer_rec_type(subject_name: str, chapter_name: str) -> str:
    sn = subject_name.lower()
    cn = chapter_name.lower()
    if "physics" in sn:
        return "derivation" if any(k in cn for k in ["optic", "wave", "electro", "magnet", "induction"]) else "numerical"
    if "chemistry" in sn:
        return "numerical" if any(k in cn for k in ["electro", "kinetic", "solution"]) else "revise"
    if "math" in sn:
        return "practice"
    if "biology" in sn:
        return "diagram"
    return "revise"


def regenerate_study_recommendations(db: Session, student_id: int) -> list[StudyRecommendation]:
    """Recompute student recommendations & a 7-day plan strictly from real recorded performance."""
    db.query(StudyRecommendation).filter(StudyRecommendation.student_id == student_id).delete()

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
    daily_minutes = profile.daily_study_minutes if profile else 120
    slot_minutes = max(25, min(60, daily_minutes // 2))

    chapter_perfs = (
        db.query(StudentPerformance)
        .filter(
            StudentPerformance.student_id == student_id,
            StudentPerformance.chapter_id.isnot(None),
            StudentPerformance.topic_id.is_(None),
            StudentPerformance.tests_count > 0,
        )
        .all()
    )

    subjects_map = {s.id: s for s in db.query(Subject).filter(Subject.is_active.is_(True)).all()}
    chapters_map = {c.id: c for c in db.query(Chapter).all()}
    topics_map = {t.id: t for t in db.query(Topic).all()}

    recs: list[StudyRecommendation] = []

    if chapter_perfs:
        # Sort weakest first
        sorted_perfs = sorted(chapter_perfs, key=lambda p: p.average_percentage)
        for idx, perf in enumerate(sorted_perfs[:7]):
            subject = subjects_map.get(perf.subject_id)
            chapter = chapters_map.get(perf.chapter_id)
            if not subject or not chapter:
                continue

            avg = round(perf.average_percentage, 1)
            if avg < 50:
                priority = "high"
                verb = "Revise"
            elif avg < 75:
                priority = "medium"
                verb = "Practise"
            else:
                priority = "low"
                verb = "Maintain mastery in"

            rec_type = _infer_rec_type(subject.name, chapter.name)
            title = f"{verb} {chapter.name} ({subject.name})"
            desc = (
                f"Your average in {chapter.name} is {avg}% across {perf.questions_attempted} attempted "
                f"question(s). Focus on marking-scheme key points and attempt a focused "
                f"{'revision' if avg < 70 else 'fresh'} test."
            )
            rec = StudyRecommendation(
                student_id=student_id,
                subject_id=subject.id,
                chapter_id=chapter.id,
                topic_id=None,
                title=title,
                description=desc,
                priority=priority,
                recommendation_type=rec_type,
                reason_metrics={
                    "average_percentage": avg,
                    "questions_attempted": perf.questions_attempted,
                    "improvement_percentage": perf.improvement_percentage,
                },
                suggested_day=DAYS_OF_WEEK[idx % 7],
                suggested_minutes=slot_minutes,
            )
            db.add(rec)
            recs.append(rec)

        # Also pull weakest specific topics if present
        topic_perfs = (
            db.query(StudentPerformance)
            .filter(
                StudentPerformance.student_id == student_id,
                StudentPerformance.topic_id.isnot(None),
                StudentPerformance.average_percentage < 70,
            )
            .order_by(StudentPerformance.average_percentage.asc())
            .limit(4)
            .all()
        )
        for idx, tperf in enumerate(topic_perfs):
            subject = subjects_map.get(tperf.subject_id)
            chapter = chapters_map.get(tperf.chapter_id)
            topic = topics_map.get(tperf.topic_id)
            if not subject or not chapter or not topic:
                continue
            rec = StudyRecommendation(
                student_id=student_id,
                subject_id=subject.id,
                chapter_id=chapter.id,
                topic_id=topic.id,
                title=f"Target weak topic: {topic.name}",
                description=(
                    f"Accuracy on {topic.name} ({subject.name} — {chapter.name}) is "
                    f"{round(tperf.average_percentage, 1)}%. Review official rubric points and practise 2–3 mark questions."
                ),
                priority="high" if tperf.average_percentage < 50 else "medium",
                recommendation_type=_infer_rec_type(subject.name, chapter.name),
                reason_metrics={
                    "average_percentage": round(tperf.average_percentage, 1),
                    "questions_attempted": tperf.questions_attempted,
                },
                suggested_day=DAYS_OF_WEEK[idx % 7],
                suggested_minutes=max(20, slot_minutes // 2),
            )
            db.add(rec)
            recs.append(rec)
    else:
        # Honest cold-start weekly starter plan across CBSE Class 12 subjects
        active_subjects = sorted(subjects_map.values(), key=lambda s: s.display_order)
        for idx, subject in enumerate(active_subjects[:6]):
            first_chapter = next((c for c in subject.chapters), None)
            rec = StudyRecommendation(
                student_id=student_id,
                subject_id=subject.id,
                chapter_id=first_chapter.id if first_chapter else None,
                topic_id=None,
                title=f"Take baseline test in {subject.name}",
                description=(
                    f"No attempts recorded yet for {subject.name}. Start with a short mixed-difficulty "
                    f"diagnostic test so AI ExamPrep can identify your weak chapters accurately."
                ),
                priority="medium",
                recommendation_type="practice",
                reason_metrics={"baseline": True},
                suggested_day=DAYS_OF_WEEK[idx % 7],
                suggested_minutes=slot_minutes,
            )
            db.add(rec)
            recs.append(rec)

    db.commit()
    for r in recs:
        db.refresh(r)
    return recs
