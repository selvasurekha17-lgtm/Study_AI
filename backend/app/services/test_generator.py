"""Test generation supporting exact requested counts with question repetition allowed.

Rules:
- Question repetition is ALLOWED in every test mode (Full Syllabus, Chapter-wise,
  Topic-wise, Previous-Year Practice, Custom Test) and in both Fresh and Revision modes.
- Previously attempted questions are NEVER excluded from Fresh Test mode.
- Always emits EXACTLY `num_questions` independent TestQuestion instances by cycling
  matching approved questions when fewer unique matches exist (e.g. 1 available & 5
  requested -> 5 instances; 3 available & 5 requested -> 5 instances; 1 available & 20
  requested -> 20 instances).
- Each repeated instance gets a unique `order_index` and independent answer/evaluation slot.
- Never fabricates questions — only returns 404 when ZERO questions match the filters.
- Preserves original question_id, is_demo badge, and source_reference metadata.
"""

import random
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.analytics import QuestionHistory
from app.models.curriculum import Chapter, Subject, Topic
from app.models.exam import Test, TestQuestion
from app.models.question import Question


def generate_student_test(
    db: Session,
    student_id: int,
    subject_id: int,
    selection_mode: str = "full_syllabus",
    chapter_id: int | None = None,
    topic_id: int | None = None,
    attempt_mode: str = "fresh",
    difficulty: str = "mixed",
    question_types: list[str] | None = None,
    marks_filter: list[int] | None = None,
    num_questions: int = 5,
    target_total_marks: int | None = None,
    is_timed: bool = True,
    duration_minutes: int | None = None,
    title: str | None = None,
) -> Test:
    if num_questions < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please request at least 1 question.",
        )

    subject = db.query(Subject).filter(Subject.id == subject_id, Subject.is_active.is_(True)).first()
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CBSE Class 12 subject not found.")

    if chapter_id is not None:
        chap = db.query(Chapter).filter(Chapter.id == chapter_id, Chapter.subject_id == subject_id).first()
        if not chap:
            raise HTTPException(status_code=400, detail="Selected chapter does not belong to the chosen subject.")
    if topic_id is not None:
        top = db.query(Topic).filter(Topic.id == topic_id).first()
        if not top or (chapter_id and top.chapter_id != chapter_id):
            raise HTTPException(status_code=400, detail="Selected topic does not match the chosen chapter.")

    # Fetch all approved Class 12 questions matching the student's selected filters
    q = (
        db.query(Question)
        .options(joinedload(Question.options), joinedload(Question.marking_scheme))
        .filter(
            Question.class_level == 12,
            Question.subject_id == subject_id,
            Question.status == "approved",
        )
    )

    if selection_mode == "chapter" and chapter_id:
        q = q.filter(Question.chapter_id == chapter_id)
    elif selection_mode == "topic" and topic_id:
        q = q.filter(Question.topic_id == topic_id)
    elif selection_mode == "pyq":
        q = q.filter(Question.academic_year.isnot(None))
    else:
        if chapter_id:
            q = q.filter(Question.chapter_id == chapter_id)
        if topic_id:
            q = q.filter(Question.topic_id == topic_id)

    if difficulty and difficulty.lower() in ("easy", "medium", "hard"):
        q = q.filter(Question.difficulty == difficulty.lower())

    if question_types:
        cleaned_types = [t.lower() for t in question_types if t]
        if cleaned_types:
            q = q.filter(Question.question_type.in_(cleaned_types))

    if marks_filter:
        cleaned_marks = [int(m) for m in marks_filter if 1 <= int(m) <= 5]
        if cleaned_marks:
            q = q.filter(Question.marks.in_(cleaned_marks))

    pool = q.all()
    if not pool:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No approved questions match your selected filters. Try broadening difficulty, marks, chapter, or topic.",
        )

    rng = random.SystemRandom()
    if attempt_mode == "revision":
        # Prioritize previously incorrect/partial questions first while keeping ALL matching questions available
        history_rows = (
            db.query(QuestionHistory)
            .filter(QuestionHistory.student_id == student_id)
            .all()
        )
        history_map = {h.question_id: h for h in history_rows}

        def _revision_priority(cand: Question) -> tuple[float, float]:
            hist = history_map.get(cand.id)
            if hist is None:
                return (0.5, rng.random())
            return (hist.last_score_ratio, rng.random())

        ordered_pool = sorted(pool, key=_revision_priority)
    else:
        # Fresh mode: include ALL matching questions (previously attempted allowed, repetition allowed!)
        ordered_pool = list(pool)
        rng.shuffle(ordered_pool)

    # Always emit EXACTLY `num_questions` instances, cycling through matching questions when needed
    chosen: list[Question] = []
    running_marks = 0
    pool_len = len(ordered_pool)
    for idx in range(num_questions):
        cand = ordered_pool[idx % pool_len]
        chosen.append(cand)
        running_marks += cand.marks

    if not title:
        mode_label = {
            "full_syllabus": "Full Syllabus",
            "chapter": "Chapter-wise",
            "topic": "Topic-wise",
            "pyq": "Previous Year Practice",
            "custom": "Custom",
        }.get(selection_mode, "Practice")
        attempt_label = "Fresh" if attempt_mode == "fresh" else "Revision"
        title = f"{subject.name} — {mode_label} ({attempt_label})"

    computed_duration = None
    if is_timed:
        mins = duration_minutes if duration_minutes and duration_minutes > 0 else max(10, running_marks * 3)
        computed_duration = mins * 60

    test = Test(
        student_id=student_id,
        subject_id=subject_id,
        chapter_id=chapter_id,
        topic_id=topic_id,
        title=title,
        selection_mode=selection_mode,
        attempt_mode=attempt_mode,
        difficulty=difficulty,
        question_types=question_types or [],
        marks_filter=marks_filter or [],
        is_timed=is_timed,
        duration_seconds=computed_duration,
        total_marks=float(running_marks),
        status="in_progress",
    )
    db.add(test)
    db.flush()

    for idx, q_obj in enumerate(chosen):
        db.add(
            TestQuestion(
                test_id=test.id,
                question_id=q_obj.id,
                order_index=idx,
                max_marks=float(q_obj.marks),
            )
        )

    db.commit()
    db.refresh(test)
    return test
