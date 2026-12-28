"""Protected administrator dashboard, PDF ingestion, question approval, and flagged eval review."""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

from pathlib import Path
from app.ai.ai_service import get_ai_configuration_status
from app.ai.answer_key_service import batch_generate_missing_answer_keys, compute_question_content_hash
from app.ai.cbse_pdf_importer import import_cbse_papers_from_data_dir
from app.ai.ocr_service import _resolve_tesseract_cmd
from app.ai.pdf_extractor import extract_raw_text_from_pdf, parse_questions_from_text
from app.api.deps import log_audit, require_admin
from app.config import BASE_DIR, settings
from app.core.uploads import ALLOWED_PAPER_EXTENSIONS, save_validated_upload
from app.database import get_db
from app.models.chatbot import ChatConversation, ChatMessage
from app.models.contributions import Notification, QuestionPaperSubmission
from app.models.curriculum import Chapter, Subject
from app.models.evaluation import Evaluation
from app.models.exam import StudentAnswer, Test
from app.models.game import GameItem, GameSession
from app.models.game_ext import BrainBreakItem, BrainBreakSession, StudentBrainBreakSeen, StudentGameItemSeen
from app.models.platform import (
    LottieBuddyVersion,
    StudentLoginSession,
    StudentReview,
    SyllabusVersion,
)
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
from app.services.version_service import get_real_app_version

router = APIRouter(prefix="/admin", tags=["Administration"])


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


@router.get("/overview")
def admin_overview(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    total_students = db.query(User).filter(User.role == UserRole.STUDENT.value).count()
    active_students = (
        db.query(User)
        .filter(User.role == UserRole.STUDENT.value, User.is_active.is_(True))
        .count()
    )
    inactive_students = max(0, total_students - active_students)
    total_tests = db.query(Test).filter(Test.status == "evaluated").count()
    total_questions = db.query(Question).count()
    approved_questions = db.query(Question).filter(Question.status == "approved").count()
    pending_questions = db.query(Question).filter(Question.status == "pending_review").count()
    duplicate_questions = db.query(Question).filter(Question.is_duplicate_of_id.isnot(None)).count()
    flagged_evals = db.query(Evaluation).filter(Evaluation.needs_manual_review.is_(True)).count()
    papers_count = db.query(QuestionPaper).count()
    avg_score_val = db.query(func.avg(Test.percentage)).filter(Test.status == "evaluated").scalar()

    recent_audit = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    total_chat_messages = db.query(ChatMessage).filter(ChatMessage.role == "user").count()
    failed_chat_requests = (
        db.query(ChatMessage)
        .filter(ChatMessage.role == "assistant", ChatMessage.status == "error")
        .count()
    )
    total_reviews = db.query(StudentReview).count()
    pending_contributions = (
        db.query(QuestionPaperSubmission)
        .filter(QuestionPaperSubmission.submission_status.in_(["pending_review", "under_review"]))
        .count()
    )
    return {
        "total_students": total_students,
        "active_students": active_students,
        "inactive_students": inactive_students,
        "pending_contributions": pending_contributions,
        "total_tests_evaluated": total_tests,
        "average_platform_score": round(float(avg_score_val or 0.0), 1),
        "total_questions": total_questions,
        "approved_questions": approved_questions,
        "pending_review_questions": pending_questions,
        "duplicate_flagged_questions": duplicate_questions,
        "flagged_evaluations": flagged_evals,
        "question_papers_uploaded": papers_count,
        "total_game_sessions": db.query(GameSession).count(),
        "total_brain_break_sessions": db.query(BrainBreakSession).count(),
        "total_chat_messages": total_chat_messages,
        "failed_chat_requests": failed_chat_requests,
        "total_reviews": total_reviews,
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
def list_students(
    search: str | None = None,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = (
        db.query(User)
        .options(joinedload(User.student_profile))
        .filter(User.role == UserRole.STUDENT.value)
    )
    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter((User.full_name.ilike(like)) | (User.email.ilike(like)))
    students = q.order_by(User.created_at.desc()).all()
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


class AdminStudentStatusRequest(BaseModel):
    is_active: bool


@router.patch("/students/{student_id}/status")
def set_student_active_status(
    student_id: int,
    payload: AdminStudentStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    student = (
        db.query(User)
        .filter(User.id == student_id, User.role == UserRole.STUDENT.value)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student account not found.")
    student.is_active = bool(payload.is_active)
    if not student.is_active:
        from app.models.user import RefreshTokenSession

        now = datetime.now(timezone.utc)
        db.query(RefreshTokenSession).filter(
            RefreshTokenSession.user_id == student.id,
            RefreshTokenSession.revoked_at.is_(None),
        ).update({RefreshTokenSession.revoked_at: now})
    db.commit()
    log_audit(
        db,
        admin.id,
        "student_account_status_changed",
        "user",
        student.id,
        {"is_active": student.is_active},
        request,
    )
    return {"id": student.id, "email": student.email, "is_active": student.is_active}


@router.get("/audit-logs")
def admin_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    safe_limit = max(1, min(300, limit))
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(safe_limit).all()
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    return [
        {
            "id": a.id,
            "actor_user_id": a.actor_user_id,
            "actor_name": user_map.get(a.actor_user_id, "System") if a.actor_user_id else "System",
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "details": a.details,
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in rows
    ]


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


# ==============================================================================
# EXTENDED ADMIN DASHBOARD ENDPOINTS (Real DB Records Only)
# ==============================================================================

class AdminReviewReplyRequest(BaseModel):
    admin_reply: str | None = Field(default=None, max_length=2000)
    is_flagged: bool | None = None


@router.get("/activity")
def admin_student_activity(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    students = (
        db.query(User)
        .filter(User.role == UserRole.STUDENT.value)
        .order_by(User.created_at.desc())
        .all()
    )
    rows = []
    for s in students:
        sessions = (
            db.query(StudentLoginSession)
            .filter(StudentLoginSession.user_id == s.id)
            .order_by(StudentLoginSession.login_at.desc())
            .all()
        )
        distinct_days: set[str] = set()
        for sess in sessions:
            if sess.login_at:
                distinct_days.add(sess.login_at.date().isoformat())
        # Also include evaluated test dates & chat dates as real active days
        test_dates = (
            db.query(Test.submitted_at)
            .filter(Test.student_id == s.id, Test.submitted_at.isnot(None))
            .all()
        )
        for (dt,) in test_dates:
            if dt:
                distinct_days.add(dt.date().isoformat())
        chat_dates = (
            db.query(ChatMessage.created_at)
            .filter(ChatMessage.student_id == s.id, ChatMessage.role == "user")
            .all()
        )
        for (dt,) in chat_dates:
            if dt:
                distinct_days.add(dt.date().isoformat())

        last_login = (
            sessions[0].login_at
            if sessions
            else s.last_login_at
        )
        last_active_candidates = [dt for dt in (
            sessions[0].last_active_at if sessions else None,
            s.last_login_at,
        ) if dt is not None]
        last_active = max(last_active_candidates) if last_active_candidates else None

        rows.append(
            {
                "student_id": s.id,
                "full_name": s.full_name,
                "email": s.email,
                "is_active": s.is_active,
                "login_count": len(sessions),
                "distinct_active_days": len(distinct_days),
                "last_login_at": last_login.isoformat() if last_login else None,
                "last_active_at": last_active.isoformat() if last_active else None,
                "tests_completed": db.query(Test)
                .filter(Test.student_id == s.id, Test.status == "evaluated")
                .count(),
                "chat_messages_sent": len(chat_dates),
                "game_sessions": db.query(GameSession)
                .filter(GameSession.student_id == s.id)
                .count(),
                "brain_break_sessions": db.query(BrainBreakSession)
                .filter(BrainBreakSession.student_id == s.id)
                .count(),
            }
        )

    recent_logins = (
        db.query(StudentLoginSession)
        .order_by(StudentLoginSession.login_at.desc())
        .limit(25)
        .all()
    )
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    return {
        "students": rows,
        "recent_sessions": [
            {
                "id": l.id,
                "user_name": user_map.get(l.user_id, f"User #{l.user_id}"),
                "login_at": l.login_at.isoformat() if l.login_at else None,
                "last_active_at": l.last_active_at.isoformat() if l.last_active_at else None,
                "logout_at": l.logout_at.isoformat() if l.logout_at else None,
                "ip_address": l.ip_address,
            }
            for l in recent_logins
        ],
    }


@router.get("/performance-analytics")
def admin_performance_analytics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    subjects = db.query(Subject).order_by(Subject.display_order).all()
    subj_stats = []
    for s in subjects:
        eval_tests = (
            db.query(Test)
            .filter(Test.subject_id == s.id, Test.status == "evaluated")
            .all()
        )
        pcts = [float(t.percentage or 0.0) for t in eval_tests]
        subj_stats.append(
            {
                "subject_id": s.id,
                "subject_name": s.name,
                "accent_color": s.accent_color,
                "tests_count": len(eval_tests),
                "average_score": round(sum(pcts) / len(pcts), 1) if pcts else 0.0,
                "highest_score": round(max(pcts), 1) if pcts else 0.0,
                "lowest_score": round(min(pcts), 1) if pcts else 0.0,
            }
        )

    all_eval = db.query(Test.percentage).filter(Test.status == "evaluated").all()
    bands = [
        {"range": "0-25%", "count": 0},
        {"range": "26-40%", "count": 0},
        {"range": "41-60%", "count": 0},
        {"range": "61-80%", "count": 0},
        {"range": "81-100%", "count": 0},
    ]
    for (p,) in all_eval:
        val = float(p or 0.0)
        if val <= 25:
            bands[0]["count"] += 1
        elif val <= 40:
            bands[1]["count"] += 1
        elif val <= 60:
            bands[2]["count"] += 1
        elif val <= 80:
            bands[3]["count"] += 1
        else:
            bands[4]["count"] += 1

    return {
        "total_evaluated_tests": len(all_eval),
        "subject_performance": subj_stats,
        "score_distribution": bands,
    }


@router.get("/reviews")
def admin_list_reviews(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    rows = db.query(StudentReview).order_by(StudentReview.created_at.desc()).all()
    user_map = {u.id: u.full_name for u in db.query(User).all()}
    avg_rating = (
        round(sum(r.rating for r in rows) / len(rows), 2) if rows else 0.0
    )
    return {
        "total_reviews": len(rows),
        "average_rating": avg_rating,
        "reviews": [
            {
                "id": r.id,
                "student_id": r.student_id,
                "student_name": user_map.get(r.student_id, f"Student #{r.student_id}"),
                "rating": r.rating,
                "category": r.category,
                "subject_name": r.subject_name,
                "comment": r.comment,
                "admin_reply": r.admin_reply,
                "is_flagged": r.is_flagged,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.patch("/reviews/{review_id}")
def admin_update_review(
    review_id: int,
    payload: AdminReviewReplyRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rec = db.query(StudentReview).filter(StudentReview.id == review_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Review not found.")
    if payload.admin_reply is not None:
        rec.admin_reply = payload.admin_reply.strip() or None
    if payload.is_flagged is not None:
        rec.is_flagged = payload.is_flagged
    db.commit()
    log_audit(db, admin.id, "review_moderated", "student_review", rec.id, request=request)
    return {"id": rec.id, "admin_reply": rec.admin_reply, "is_flagged": rec.is_flagged}


@router.delete("/reviews/{review_id}")
def admin_delete_review(
    review_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rec = db.query(StudentReview).filter(StudentReview.id == review_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Review not found.")
    db.delete(rec)
    db.commit()
    log_audit(db, admin.id, "review_deleted", "student_review", review_id, request=request)
    return {"deleted": True, "id": review_id}


@router.get("/game-analytics")
def admin_game_analytics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    subjects = db.query(Subject).order_by(Subject.display_order).all()
    subject_stats = []
    for s in subjects:
        sessions = db.query(GameSession).filter(GameSession.subject_id == s.id).all()
        completed = [x for x in sessions if x.status in ("completed", "expired")]
        pool_size = db.query(GameItem).filter(GameItem.subject_id == s.id).count()
        seen_entries = (
            db.query(StudentGameItemSeen)
            .join(GameItem, GameItem.id == StudentGameItemSeen.game_item_id)
            .filter(GameItem.subject_id == s.id)
            .count()
        )
        avg_score = round(sum(x.score for x in completed) / len(completed), 1) if completed else 0.0
        comp_rate = round((len(completed) / len(sessions)) * 100.0, 1) if sessions else 0.0
        subject_stats.append(
            {
                "subject_id": s.id,
                "subject_name": s.name,
                "game_name": s.game_name,
                "accent_color": s.accent_color,
                "pool_size": pool_size,
                "total_sessions": len(sessions),
                "completed_sessions": len(completed),
                "completion_rate_pct": comp_rate,
                "average_score": avg_score,
                "unique_seen_records": seen_entries,
            }
        )

    bb_sessions = db.query(BrainBreakSession).all()
    bb_completed = [x for x in bb_sessions if x.status == "completed"]
    bb_pool = db.query(BrainBreakItem).count()
    bb_seen = db.query(StudentBrainBreakSeen).count()
    return {
        "subjects": subject_stats,
        "brain_break": {
            "pool_size": bb_pool,
            "total_sessions": len(bb_sessions),
            "completed_sessions": len(bb_completed),
            "completion_rate_pct": round((len(bb_completed) / len(bb_sessions)) * 100.0, 1) if bb_sessions else 0.0,
            "average_score": round(sum(x.score for x in bb_completed) / len(bb_completed), 1) if bb_completed else 0.0,
            "unique_seen_records": bb_seen,
        },
    }


@router.get("/chatbot-analytics")
def admin_chatbot_analytics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    total_convs = db.query(ChatConversation).count()
    user_msgs = db.query(ChatMessage).filter(ChatMessage.role == "user").all()
    bot_ok = (
        db.query(ChatMessage)
        .filter(ChatMessage.role == "assistant", ChatMessage.status == "ok")
        .all()
    )
    bot_err = (
        db.query(ChatMessage)
        .filter(ChatMessage.role == "assistant", ChatMessage.status == "error")
        .all()
    )
    latencies = [m.latency_ms for m in bot_ok if m.latency_ms is not None]
    avg_latency = round(sum(latencies) / len(latencies), 0) if latencies else 0

    by_subject: dict[str, int] = {}
    for m in user_msgs:
        key = m.subject_name or "General"
        by_subject[key] = by_subject.get(key, 0) + 1

    err_breakdown: dict[str, int] = {}
    for m in bot_err:
        key = m.error_code or "unknown"
        err_breakdown[key] = err_breakdown.get(key, 0) + 1

    recent_errors = [
        {
            "id": m.id,
            "error_code": m.error_code,
            "message": m.content[:200],
            "model": m.model,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in sorted(bot_err, key=lambda x: x.created_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)[:10]
    ]

    return {
        "total_conversations": total_convs,
        "total_user_messages": len(user_msgs),
        "successful_responses": len(bot_ok),
        "failed_requests": len(bot_err),
        "avg_response_time_ms": int(avg_latency),
        "unique_students": len({m.student_id for m in user_msgs}),
        "subject_breakdown": [
            {"subject": k, "count": v}
            for k, v in sorted(by_subject.items(), key=lambda x: x[1], reverse=True)
        ],
        "error_breakdown": err_breakdown,
        "recent_errors": recent_errors,
    }


@router.get("/system-monitoring")
def admin_system_monitoring(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    db_ok = True
    db_error = None
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_ok = False
        db_error = str(exc)[:200]

    db_size_bytes = None
    if settings.is_sqlite:
        raw_path = settings.DATABASE_URL.replace("sqlite:///", "", 1)
        p = Path(raw_path)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        if p.exists():
            db_size_bytes = p.stat().st_size

    ai_status = get_ai_configuration_status()
    gemini_key_present = bool((settings.GEMINI_API_KEY or "").strip())
    tesseract_path = _resolve_tesseract_cmd()
    ocr_status = {
        "configured_engine": settings.OCR_ENGINE,
        "gemini_vision_key_present": gemini_key_present,
        "tesseract_detected": bool(tesseract_path),
    }

    from app.services.syllabus_scheduler import read_scheduler_status

    app_ver = get_real_app_version()
    active_lottie = (
        db.query(LottieBuddyVersion)
        .filter(LottieBuddyVersion.is_active.is_(True))
        .order_by(LottieBuddyVersion.created_at.desc())
        .first()
    )
    active_syllabus = (
        db.query(SyllabusVersion)
        .order_by(SyllabusVersion.created_at.desc())
        .first()
    )
    q_count = db.query(Question).count()
    component_versions = [
        {"name": "Application", "version": app_ver["version_number"], "source": app_ver["source"]},
        {"name": "Lottie Buddy1 Asset", "version": active_lottie.version_number if active_lottie else "—", "source": active_lottie.asset_name if active_lottie else "missing"},
        {"name": "Chatbot (Gemini)", "version": "1.1.0", "source": "backend/app/api/chatbot.py"},
        {"name": "SplitFlapText", "version": "1.1.0", "source": "frontend/src/components/animations/SplitFlapText.tsx"},
        {"name": "DecryptedText", "version": "1.0.0", "source": "frontend/src/components/animations/DecryptedText.tsx"},
        {"name": "SlingButton", "version": "1.0.0", "source": "frontend/src/components/animations/SlingButton.tsx"},
        {"name": "AgentRelay", "version": "1.0.0", "source": "frontend/src/components/animations/AgentRelay.tsx"},
        {"name": "CBSE Syllabus", "version": active_syllabus.version_number if active_syllabus else "unchecked", "source": active_syllabus.academic_session if active_syllabus else "2025-26 / 2026-27"},
        {"name": "Question Bank", "version": f"{q_count} items", "source": "questions table"},
    ]

    return {
        "backend_status": "healthy",
        "environment": settings.ENVIRONMENT,
        "app_version": app_ver,
        "component_versions": component_versions,
        "syllabus_scheduler": read_scheduler_status(),
        "database": {
            "status": "connected" if db_ok else "error",
            "dialect": "sqlite" if settings.is_sqlite else "postgresql",
            "size_kb": round(db_size_bytes / 1024, 1) if db_size_bytes is not None else None,
            "error": db_error,
        },
        "gemini_api": {
            "key_configured": gemini_key_present,
            "model": settings.GEMINI_MODEL,
            "provider_setting": settings.LLM_PROVIDER,
            "ai_evaluation_status": ai_status.get("status"),
        },
        "ocr": ocr_status,
        "active_lottie_version": active_lottie.version_number if active_lottie else None,
        "active_syllabus_status": active_syllabus.update_status if active_syllabus else "pending_check",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


# ==============================================================================
# ADMIN STUDENT QUESTION PAPER APPROVAL WORKFLOW
# ==============================================================================

class AdminRejectPaperRequest(BaseModel):
    rejection_reason: str = Field(min_length=3, max_length=1500)


def _serialize_admin_submission(
    s: QuestionPaperSubmission,
    student: User | None,
    reviewer: User | None,
    include_text: bool = False,
) -> dict:
    data = {
        "id": s.id,
        "student_id": s.student_id,
        "student_name": student.full_name if student else f"Student #{s.student_id}",
        "student_email": student.email if student else "",
        "subject_id": s.subject_id,
        "subject_name": s.subject_name,
        "academic_year": s.academic_year,
        "class_level": s.class_level,
        "exam_type": s.exam_type,
        "title": s.title,
        "description": s.description,
        "original_filename": s.original_filename,
        "file_size_bytes": s.file_size_bytes,
        "file_hash": s.file_hash[:16],
        "detected_subject": s.detected_subject,
        "detected_class": s.detected_class,
        "validation_status": s.validation_status,
        "validation_confidence": round(float(s.validation_confidence or 0.0), 2),
        "validation_message": s.validation_message,
        "submission_status": s.submission_status,
        "approved_paper_id": s.approved_paper_id,
        "reviewed_by_name": reviewer.full_name if reviewer else None,
        "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "rejection_reason": s.rejection_reason,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "preview_url": f"/api/v1/admin/question-papers/{s.id}/file",
    }
    if include_text:
        data["extracted_text"] = s.extracted_text or ""
    return data


@router.get("/question-papers/pending")
def admin_list_student_paper_submissions(
    status_filter: str = "pending_review",
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(QuestionPaperSubmission)
    sf = (status_filter or "pending_review").strip().lower()
    if sf == "pending_review":
        q = q.filter(QuestionPaperSubmission.submission_status.in_(["pending_review", "under_review"]))
    elif sf in ("approved", "rejected", "under_review"):
        q = q.filter(QuestionPaperSubmission.submission_status == sf)
    rows = q.order_by(QuestionPaperSubmission.created_at.desc()).all()
    users = {u.id: u for u in db.query(User).all()}
    pending_count = (
        db.query(QuestionPaperSubmission)
        .filter(QuestionPaperSubmission.submission_status.in_(["pending_review", "under_review"]))
        .count()
    )
    return {
        "pending_count": pending_count,
        "submissions": [
            _serialize_admin_submission(
                r,
                users.get(r.student_id),
                users.get(r.reviewed_by_id) if r.reviewed_by_id else None,
            )
            for r in rows
        ],
    }


@router.get("/question-papers/{submission_id}")
def admin_get_student_paper_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    sub = db.query(QuestionPaperSubmission).filter(QuestionPaperSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    student = db.query(User).filter(User.id == sub.student_id).first()
    reviewer = db.query(User).filter(User.id == sub.reviewed_by_id).first() if sub.reviewed_by_id else None
    return _serialize_admin_submission(sub, student, reviewer, include_text=True)


@router.get("/question-papers/{submission_id}/file")
def admin_preview_student_paper_pdf(
    submission_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    sub = db.query(QuestionPaperSubmission).filter(QuestionPaperSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    path = Path(sub.file_path).resolve()
    if not str(path).startswith(str(settings.upload_path.resolve())) or not path.exists():
        raise HTTPException(status_code=404, detail="Stored PDF file is missing.")
    return FileResponse(str(path), media_type="application/pdf", filename=sub.original_filename)


@router.post("/question-papers/{submission_id}/approve")
def admin_approve_student_paper(
    submission_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    sub = db.query(QuestionPaperSubmission).filter(QuestionPaperSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    if sub.submission_status == "approved" or sub.approved_paper_id is not None:
        raise HTTPException(
            status_code=409,
            detail="This submission has already been approved and published to the central repository.",
        )
    if sub.submission_status not in ("pending_review", "under_review"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve a submission with status '{sub.submission_status}'.",
        )
    if sub.validation_status not in ("valid", "needs_manual_review"):
        raise HTTPException(
            status_code=400,
            detail=f"Submission failed validation ({sub.validation_status}) and cannot be approved.",
        )

    pdf_path = Path(sub.file_path).resolve()
    if not str(pdf_path).startswith(str(settings.upload_path.resolve())) or not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Submission PDF file does not exist on disk.")

    now = datetime.now(timezone.utc)
    paper_type_map = {
        "CBSE Board Examination": "previous_year",
        "Model Examination": "sample_paper",
        "School Examination": "school_exam",
        "Other": "supplementary",
    }

    try:
        paper = QuestionPaper(
            title=sub.title,
            subject_id=sub.subject_id,
            class_level=12,
            academic_year=sub.academic_year,
            paper_type=paper_type_map.get(sub.exam_type, "supplementary"),
            source_reference=f"Student Contributed ({sub.exam_type}, {sub.academic_year}) — Approved #{sub.id}",
            original_filename=sub.original_filename,
            stored_file_path=str(pdf_path),
            file_size_bytes=sub.file_size_bytes,
            extracted_raw_text=sub.extracted_text,
            extraction_status="approved",
            is_demo=False,
            uploaded_by_id=sub.student_id,
        )
        db.add(paper)
        db.flush()

        sub.submission_status = "approved"
        sub.approved_paper_id = paper.id
        sub.reviewed_by_id = admin.id
        sub.reviewed_at = now
        sub.rejection_reason = None

        db.add(
            Notification(
                recipient_id=sub.student_id,
                notification_type="paper_approved",
                title="Question Paper Approved!",
                message=(
                    f"Great news! Your contributed {sub.subject_name} ({sub.academic_year}) "
                    f"question paper '{sub.title}' has been approved and is now available to all students."
                ),
                entity_type="question_paper_submission",
                entity_id=sub.id,
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Approval transaction failed: {exc}")

    log_audit(
        db,
        admin.id,
        "student_paper_approved",
        "question_paper_submission",
        sub.id,
        {"approved_paper_id": paper.id, "subject": sub.subject_name},
        request,
    )
    return {
        "submission_id": sub.id,
        "submission_status": sub.submission_status,
        "approved_paper_id": paper.id,
        "reviewed_at": now.isoformat(),
    }


@router.post("/question-papers/{submission_id}/reject")
def admin_reject_student_paper(
    submission_id: int,
    payload: AdminRejectPaperRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    reason = payload.rejection_reason.strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Please provide a clear rejection reason.")

    sub = db.query(QuestionPaperSubmission).filter(QuestionPaperSubmission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    if sub.submission_status == "approved":
        raise HTTPException(status_code=409, detail="Approved submissions cannot be rejected.")
    if sub.submission_status == "rejected":
        raise HTTPException(status_code=409, detail="This submission has already been rejected.")

    now = datetime.now(timezone.utc)
    sub.submission_status = "rejected"
    sub.rejection_reason = reason
    sub.reviewed_by_id = admin.id
    sub.reviewed_at = now

    db.add(
        Notification(
            recipient_id=sub.student_id,
            notification_type="paper_rejected",
            title="Question Paper Submission Rejected",
            message=(
                f"Your {sub.subject_name} ({sub.academic_year}) submission '{sub.title}' "
                f"was not approved.\nReason: {reason}"
            ),
            entity_type="question_paper_submission",
            entity_id=sub.id,
        )
    )
    db.commit()

    log_audit(
        db,
        admin.id,
        "student_paper_rejected",
        "question_paper_submission",
        sub.id,
        {"reason": reason[:200]},
        request,
    )
    return {
        "submission_id": sub.id,
        "submission_status": sub.submission_status,
        "rejection_reason": reason,
        "reviewed_at": now.isoformat(),
    }
