"""Protected administrator dashboard, PDF ingestion, question approval, and flagged eval review."""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from pathlib import Path
from app.ai.answer_key_service import batch_generate_missing_answer_keys, compute_question_content_hash
from app.ai.cbse_pdf_importer import import_cbse_papers_from_data_dir
from app.ai.pdf_extractor import extract_raw_text_from_pdf, parse_questions_from_text
from app.api.deps import log_audit, require_admin
from app.core.uploads import ALLOWED_PAPER_EXTENSIONS, save_validated_upload
from app.database import get_db
from app.models.curriculum import Chapter, Subject
from app.models.evaluation import Evaluation
from app.models.exam import StudentAnswer, Test
from app.models.game import GameSession
from app.models.question import (
    MarkingPoint,
    MarkingScheme,
    Question,
    QuestionOption,
    QuestionPaper,
)
from app.models.user import AuditLog, User, UserRole
from app.schemas import (
    AdminChapterCreate,
    AdminQuestionUpdate,
    AdminReviewEvaluationRequest,
    AdminSubjectCreate,
)

router = APIRouter(prefix="/admin", tags=["Administration"])


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


@router.get("/overview")
def admin_overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    total_students = db.query(User).filter(User.role == UserRole.STUDENT.value).count()
    total_tests = db.query(Test).filter(Test.status == "evaluated").count()
    total_questions = db.query(Question).count()
    approved_questions = db.query(Question).filter(Question.status == "approved").count()
    pending_questions = db.query(Question).filter(Question.status == "pending_review").count()
    duplicate_questions = db.query(Question).filter(Question.is_duplicate_of_id.isnot(None)).count()
    flagged_evals = db.query(Evaluation).filter(Evaluation.needs_manual_review.is_(True)).count()
    papers_count = db.query(QuestionPaper).count()
    avg_score_val = db.query(func.avg(Test.percentage)).filter(Test.status == "evaluated").scalar()

    recent_audit = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    return {
        "total_students": total_students,
        "total_tests_evaluated": total_tests,
        "average_platform_score": round(float(avg_score_val or 0.0), 1),
        "total_questions": total_questions,
        "approved_questions": approved_questions,
        "pending_review_questions": pending_questions,
        "duplicate_flagged_questions": duplicate_questions,
        "flagged_evaluations": flagged_evals,
        "question_papers_uploaded": papers_count,
        "total_game_sessions": db.query(GameSession).count(),
        "recent_activity": [
            {
                "id": a.id,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in recent_audit
        ],
    }


@router.get("/students")
def list_students(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    students = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.role == UserRole.STUDENT.value)
        .order_by(User.created_at.desc())
        .all()
    )
    out = []
    for s in students:
        tests_cnt = db.query(Test).filter(Test.student_id == s.id, Test.status == "evaluated").count()
        avg_val = (
            db.query(func.avg(Test.percentage))
            .filter(Test.student_id == s.id, Test.status == "evaluated")
            .scalar()
        )
        out.append(
            {
                "id": s.id,
                "full_name": s.full_name,
                "email": s.email,
                "is_active": s.is_active,
                "tests_attended": tests_cnt,
                "average_score": round(float(avg_val or 0.0), 1),
                "total_xp": s.student_profile.total_xp if s.student_profile else 0,
                "streak_days": s.student_profile.current_streak_days if s.student_profile else 0,
                "last_login_at": s.last_login_at.isoformat() if s.last_login_at else None,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
        )
    return out


@router.post("/subjects")
def create_subject(
    payload: AdminSubjectCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    slug = _slugify(payload.name)
    if db.query(Subject).filter((Subject.slug == slug) | (Subject.name == payload.name)).first():
        raise HTTPException(status_code=409, detail="Subject already exists.")
    if "organic" in payload.name.lower():
        raise HTTPException(
            status_code=400,
            detail="Organic Chemistry must be organised as chapters under Chemistry, not as a separate subject.",
        )
    s = Subject(
        name=payload.name.strip(),
        slug=slug,
        code=payload.code.strip(),
        class_level=12,
        description=payload.description.strip(),
        accent_color=payload.accent_color,
        icon_name=payload.icon_name,
        game_name=payload.game_name.strip(),
        max_board_marks=payload.max_board_marks,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    log_audit(db, admin.id, "subject_created", "subject", s.id, {"name": s.name}, request)
    return {"id": s.id, "name": s.name, "slug": s.slug}


@router.post("/chapters")
def create_chapter(
    payload: AdminChapterCreate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    slug = _slugify(payload.name)
    if db.query(Chapter).filter(Chapter.subject_id == subj.id, Chapter.slug == slug).first():
        raise HTTPException(status_code=409, detail="Chapter already exists in this subject.")
    c = Chapter(
        subject_id=subj.id,
        name=payload.name.strip(),
        slug=slug,
        chapter_number=payload.chapter_number,
        description=payload.description.strip(),
        weightage_marks=payload.weightage_marks,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    log_audit(db, admin.id, "chapter_created", "chapter", c.id, {"name": c.name}, request)
    return {"id": c.id, "name": c.name, "subject_id": c.subject_id}


@router.get("/papers")
def list_papers(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    papers = db.query(QuestionPaper).order_by(QuestionPaper.created_at.desc()).all()
    subjects = {s.id: s.name for s in db.query(Subject).all()}
    return [
        {
            "id": p.id,
            "title": p.title,
            "subject_id": p.subject_id,
            "subject_name": subjects.get(p.subject_id, ""),
            "academic_year": p.academic_year,
            "paper_type": p.paper_type,
            "source_reference": p.source_reference,
            "original_filename": p.original_filename,
            "extraction_status": p.extraction_status,
            "is_demo": p.is_demo,
            "questions_count": len(p.questions),
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in papers
    ]


@router.post("/papers/upload-pdf")
async def upload_and_extract_pdf(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(...),
    subject_id: int = Form(...),
    default_chapter_id: int = Form(...),
    academic_year: int = Form(...),
    paper_type: str = Form("previous_year"),
    source_reference: str = Form(""),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    subj = db.query(Subject).filter(Subject.id == subject_id).first()
    chap = db.query(Chapter).filter(Chapter.id == default_chapter_id, Chapter.subject_id == subject_id).first()
    if not subj or not chap:
        raise HTTPException(status_code=400, detail="Valid subject_id and matching default_chapter_id required.")

    saved_meta = await save_validated_upload(
        file=file,
        subdir="question_papers",
        allowed_extensions=ALLOWED_PAPER_EXTENSIONS,
        max_bytes=25 * 1024 * 1024,
    )

    paper = QuestionPaper(
        title=title.strip(),
        subject_id=subject_id,
        class_level=12,
        academic_year=academic_year,
        paper_type=paper_type,
        source_reference=source_reference.strip() or f"Admin Upload — {saved_meta['original_filename']}",
        original_filename=saved_meta["original_filename"],
        stored_file_path=saved_meta["storage_path"],
        file_size_bytes=saved_meta["file_size_bytes"],
        extraction_status="pending",
        is_demo=False,
        uploaded_by_id=admin.id,
    )
    db.add(paper)
    db.flush()

    extracted_count = 0
    dup_count = 0
    try:
        raw_text = extract_raw_text_from_pdf(saved_meta["storage_path"])
        paper.extracted_raw_text = raw_text

        existing = [
            (q.id, q.question_text)
            for q in db.query(Question.id, Question.question_text)
            .filter(Question.subject_id == subject_id)
            .all()
        ]
        parsed_items = parse_questions_from_text(raw_text, existing)
        for item in parsed_items:
            q_obj = Question(
                paper_id=paper.id,
                class_level=12,
                subject_id=subject_id,
                chapter_id=default_chapter_id,
                question_number=item["question_number"],
                question_text=item["question_text"],
                question_type=item["question_type"],
                marks=item["marks"],
                difficulty=item["difficulty"],
                academic_year=academic_year,
                source_reference=paper.source_reference,
                has_diagram_or_equation=item["has_diagram_or_equation"],
                status="pending_review",  # Always require manual admin review before publication
                is_demo=False,
                is_duplicate_of_id=item["is_duplicate_of_id"],
                similarity_score=item["similarity_score"],
            )
            db.add(q_obj)
            db.flush()
            for opt in item["options"]:
                db.add(
                    QuestionOption(
                        question_id=q_obj.id,
                        option_label=opt["option_label"],
                        option_text=opt["option_text"],
                        is_correct=False,
                    )
                )
            extracted_count += 1
            if item["is_duplicate_of_id"]:
                dup_count += 1

        paper.extraction_status = "processed"
    except Exception as exc:
        paper.extraction_status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"PDF extraction failed: {exc}")

    db.commit()
    log_audit(
        db,
        admin.id,
        "pdf_paper_ingested",
        "question_paper",
        paper.id,
        {"extracted": extracted_count, "duplicates_flagged": dup_count},
        request,
    )
    return {
        "paper_id": paper.id,
        "title": paper.title,
        "extraction_status": paper.extraction_status,
        "questions_extracted": extracted_count,
        "duplicates_flagged": dup_count,
        "message": "PDF processed. Review and approve extracted questions before students can see them.",
    }


@router.post("/papers/import-data-dir")
def trigger_data_dir_import(
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Idempotently ingest CBSE Class 12 PDFs located inside backend/data."""
    data_dir = Path(__file__).resolve().parent.parent.parent / "data"
    if not data_dir.exists():
        raise HTTPException(status_code=404, detail="backend/data directory not found.")
    result = import_cbse_papers_from_data_dir(db, data_dir, admin_user_id=admin.id)
    log_audit(
        db,
        admin.id,
        "cbse_data_dir_imported",
        "question_paper",
        None,
        {
            "papers_processed": result["papers_processed"],
            "questions_added": result["questions_added_verified"],
            "duplicates_skipped": result["questions_skipped_duplicate"],
        },
        request,
    )
    return result


@router.get("/questions")
def list_questions(
    status_filter: str | None = None,
    subject_id: int | None = None,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(Question).options(
        joinedload(Question.options),
        joinedload(Question.marking_scheme).joinedload(MarkingScheme.points),
    )
    if status_filter:
        q = q.filter(Question.status == status_filter)
    if subject_id:
        q = q.filter(Question.subject_id == subject_id)
    rows = q.order_by(Question.created_at.desc()).limit(150).all()

    subjects = {s.id: s.name for s in db.query(Subject).all()}
    chapters = {c.id: c.name for c in db.query(Chapter).all()}

    return [
        {
            "id": r.id,
            "paper_id": r.paper_id,
            "subject_id": r.subject_id,
            "subject_name": subjects.get(r.subject_id, ""),
            "chapter_id": r.chapter_id,
            "chapter_name": chapters.get(r.chapter_id, ""),
            "question_number": r.question_number,
            "question_text": r.question_text,
            "question_type": r.question_type,
            "marks": r.marks,
            "difficulty": r.difficulty,
            "academic_year": r.academic_year,
            "source_reference": r.source_reference,
            "status": r.status,
            "is_demo": r.is_demo,
            "is_duplicate_of_id": r.is_duplicate_of_id,
            "similarity_score": r.similarity_score,
            "options": [
                {"option_label": o.option_label, "option_text": o.option_text, "is_correct": o.is_correct}
                for o in r.options
            ],
            "marking_scheme": {
                "official_answer": r.marking_scheme.official_answer,
                "explanation": r.marking_scheme.explanation,
                "points": [
                    {
                        "description": p.description,
                        "marks_allocated": p.marks_allocated,
                        "required_keywords": p.required_keywords,
                    }
                    for p in r.marking_scheme.points
                ],
            }
            if r.marking_scheme
            else None,
        }
        for r in rows
    ]


@router.post("/questions/generate-answer-keys")
def admin_generate_missing_answer_keys(
    subject_id: int | None = None,
    limit: int = 25,
    request: Request = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Batch-generate cached AI answer keys for MCQs missing official keys (admin-only)."""
    result = batch_generate_missing_answer_keys(db, subject_id=subject_id, limit=limit)
    log_audit(
        db,
        admin.id,
        "ai_answer_keys_batch_generated",
        "question",
        None,
        {"generated": result["generated"], "pending_review": result["pending_review"]},
        request,
    )
    return result


@router.post("/questions/{question_id}/verify-answer-key")
def admin_verify_answer_key(
    question_id: int,
    correct_option_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Approve or override an MCQ answer key and promote provenance to ADMIN_VERIFIED."""
    q = (
        db.query(Question)
        .options(joinedload(Question.options))
        .filter(Question.id == question_id)
        .first()
    )
    if not q or q.question_type != "mcq":
        raise HTTPException(status_code=404, detail="MCQ question not found.")
    target = next((o for o in q.options if o.id == correct_option_id), None)
    if not target:
        raise HTTPException(status_code=400, detail="Specified option ID does not belong to this question.")
    for o in q.options:
        o.is_correct = o.id == target.id
    q.answer_key_source = "ADMIN_VERIFIED"
    q.answer_key_confidence = 1.0
    q.answer_key_content_hash = compute_question_content_hash(q)
    q.verified_by_id = admin.id
    q.verified_at = datetime.now(timezone.utc)
    db.commit()
    log_audit(db, admin.id, "answer_key_admin_verified", "question", q.id, {"option_id": target.id}, request)
    return {
        "question_id": q.id,
        "correct_option_id": target.id,
        "correct_option_label": target.option_label,
        "answer_key_source": "ADMIN_VERIFIED",
    }


@router.patch("/questions/{question_id}")
def update_question(
    question_id: int,
    payload: AdminQuestionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")

    if payload.question_text is not None:
        q.question_text = payload.question_text.strip()
    if payload.subject_id is not None:
        q.subject_id = payload.subject_id
    if payload.chapter_id is not None:
        q.chapter_id = payload.chapter_id
    if payload.topic_id is not None:
        q.topic_id = payload.topic_id
    if payload.question_type is not None:
        q.question_type = payload.question_type
    if payload.marks is not None:
        q.marks = payload.marks
    if payload.difficulty is not None:
        q.difficulty = payload.difficulty
    if payload.academic_year is not None:
        q.academic_year = payload.academic_year
    if payload.status is not None:
        q.status = payload.status
        if payload.status == "approved":
            q.verified_by_id = admin.id
            q.verified_at = datetime.now(timezone.utc)

    if payload.options is not None:
        db.query(QuestionOption).filter(QuestionOption.question_id == q.id).delete()
        for opt in payload.options:
            db.add(
                QuestionOption(
                    question_id=q.id,
                    option_label=opt.option_label.upper(),
                    option_text=opt.option_text,
                    is_correct=opt.is_correct,
                )
            )

    if payload.official_answer is not None or payload.marking_points is not None:
        scheme = db.query(MarkingScheme).filter(MarkingScheme.question_id == q.id).first()
        if not scheme:
            scheme = MarkingScheme(
                question_id=q.id,
                official_answer=payload.official_answer or "",
                explanation=payload.explanation or "",
            )
            db.add(scheme)
            db.flush()
        else:
            if payload.official_answer is not None:
                scheme.official_answer = payload.official_answer
            if payload.explanation is not None:
                scheme.explanation = payload.explanation
        if payload.marking_points is not None:
            db.query(MarkingPoint).filter(MarkingPoint.marking_scheme_id == scheme.id).delete()
            for idx, mp in enumerate(payload.marking_points):
                db.add(
                    MarkingPoint(
                        marking_scheme_id=scheme.id,
                        point_order=idx + 1,
                        description=mp.description,
                        marks_allocated=mp.marks_allocated,
                        accepted_alternatives=mp.accepted_alternatives,
                        required_keywords=mp.required_keywords,
                        concept_key=mp.concept_key,
                    )
                )

    db.commit()
    log_audit(db, admin.id, "question_updated", "question", q.id, {"status": q.status}, request)
    return {"id": q.id, "status": q.status, "message": "Question updated successfully."}


@router.get("/flagged-evaluations")
def list_flagged_evaluations(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    evals = (
        db.query(Evaluation)
        .filter(Evaluation.needs_manual_review.is_(True))
        .order_by(Evaluation.evaluated_at.desc())
        .all()
    )
    out = []
    for ev in evals:
        ans = db.query(StudentAnswer).filter(StudentAnswer.id == ev.student_answer_id).first()
        q = db.query(Question).filter(Question.id == ev.question_id).first()
        student = db.query(User).filter(User.id == ans.student_id).first() if ans else None
        out.append(
            {
                "evaluation_id": ev.id,
                "test_id": ev.test_id,
                "student_name": student.full_name if student else "Unknown",
                "question_text": q.question_text if q else "",
                "student_answer": (ans.ocr_verified_text or ans.typed_answer or "") if ans else "",
                "max_marks": ev.max_marks,
                "awarded_marks": ev.awarded_marks,
                "confidence": ev.confidence,
                "review_reason": ev.review_reason,
                "suggested_answer": ev.suggested_answer,
            }
        )
    return out


@router.post("/flagged-evaluations/{evaluation_id}/resolve")
def resolve_flagged_evaluation(
    evaluation_id: int,
    payload: AdminReviewEvaluationRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    ev = db.query(Evaluation).filter(Evaluation.id == evaluation_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    if payload.awarded_marks > ev.max_marks:
        raise HTTPException(status_code=400, detail=f"Marks cannot exceed maximum marks ({ev.max_marks}).")

    old_marks = ev.awarded_marks
    ev.awarded_marks = round(payload.awarded_marks, 2)
    ev.is_correct = ev.awarded_marks >= ev.max_marks * 0.99
    ev.evaluation_method = "manual_override"
    ev.needs_manual_review = False
    ev.confidence = 1.0
    ev.reviewed_by_admin_id = admin.id
    ev.reviewed_at = datetime.now(timezone.utc)
    if payload.explanation.strip():
        ev.explanation = payload.explanation.strip()

    # Recalculate parent test totals
    test = db.query(Test).filter(Test.id == ev.test_id).first()
    if test:
        all_evals = db.query(Evaluation).filter(Evaluation.test_id == test.id).all()
        test.obtained_marks = round(sum(e.awarded_marks for e in all_evals), 2)
        test.percentage = round((test.obtained_marks / test.total_marks * 100.0) if test.total_marks > 0 else 0.0, 2)

    db.commit()
    log_audit(
        db,
        admin.id,
        "evaluation_manual_override",
        "evaluation",
        ev.id,
        {"old_marks": old_marks, "new_marks": ev.awarded_marks},
        request,
    )
    return {"evaluation_id": ev.id, "awarded_marks": ev.awarded_marks, "status": "resolved"}
