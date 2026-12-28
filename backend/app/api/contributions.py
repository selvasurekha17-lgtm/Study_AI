"""Student question-paper contribution & central approved repository endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, log_audit, require_student
from app.config import settings
from app.core.uploads import ALLOWED_PAPER_EXTENSIONS, save_validated_upload
from app.database import get_db
from app.models.contributions import Notification, QuestionPaperSubmission
from app.models.curriculum import Subject
from app.models.question import QuestionPaper
from app.models.user import User, UserRole
from app.services.paper_validation_service import SUPPORTED_SUBJECTS, validate_student_paper

router = APIRouter(prefix="/question-papers", tags=["Question Paper Contributions"])

ALLOWED_EXAM_TYPES = {
    "CBSE Board Examination",
    "Model Examination",
    "School Examination",
    "Other",
}


def _serialize_submission(s: QuestionPaperSubmission) -> dict:
    return {
        "id": s.id,
        "student_id": s.student_id,
        "subject_id": s.subject_id,
        "subject_name": s.subject_name,
        "academic_year": s.academic_year,
        "class_level": s.class_level,
        "exam_type": s.exam_type,
        "title": s.title,
        "description": s.description,
        "original_filename": s.original_filename,
        "file_size_bytes": s.file_size_bytes,
        "detected_subject": s.detected_subject,
        "detected_class": s.detected_class,
        "validation_status": s.validation_status,
        "validation_confidence": round(float(s.validation_confidence or 0.0), 2),
        "validation_message": s.validation_message,
        "submission_status": s.submission_status,
        "approved_paper_id": s.approved_paper_id,
        "rejection_reason": s.rejection_reason,
        "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "preview_url": f"/api/v1/question-papers/my-submissions/{s.id}/file",
    }


def _remove_file_quietly(path_str: str | None) -> None:
    if not path_str:
        return
    try:
        p = Path(path_str)
        if p.exists():
            p.unlink()
    except OSError:
        pass


@router.post("/submit", status_code=status.HTTP_201_CREATED)
async def submit_question_paper(
    request: Request,
    file: UploadFile = File(...),
    subject_name: str = Form(...),
    academic_year: int = Form(...),
    exam_type: str = Form("CBSE Board Examination"),
    description: str = Form(""),
    title: str = Form(""),
    class_level: int = Form(12),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    if int(class_level) != 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only Class 12 question papers are currently supported on Study_AI.",
        )

    cleaned_subj = (subject_name or "").strip()
    if cleaned_subj not in SUPPORTED_SUBJECTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": "unsupported_subject",
                "title": "Subject Not Supported",
                "message": (
                    f"Subject Not Supported\n\n"
                    f"{cleaned_subj or 'This subject'} is currently not available on Study_AI. "
                    "Please upload a question paper belonging to one of our supported subjects: "
                    f"{', '.join(SUPPORTED_SUBJECTS)}."
                ),
            },
        )

    if academic_year < 2010 or academic_year > 2030:
        raise HTTPException(status_code=400, detail="Please enter a valid academic year (2010–2030).")

    exam_clean = (exam_type or "Other").strip()
    if exam_clean not in ALLOWED_EXAM_TYPES:
        exam_clean = "Other"

    subj_row = (
        db.query(Subject)
        .filter(Subject.name == cleaned_subj, Subject.class_level == 12)
        .first()
    )
    if not subj_row:
        raise HTTPException(status_code=404, detail=f"Supported subject '{cleaned_subj}' not found in curriculum.")

    # Secure file validation (extension, size, magic bytes, safe path)
    saved = await save_validated_upload(
        file=file,
        subdir=f"contributions/student_{current_user.id}",
        allowed_extensions=ALLOWED_PAPER_EXTENSIONS,
        max_bytes=20 * 1024 * 1024,
    )

    # Automatic PDF integrity, duplicate, Class 12 & subject-content validation
    outcome = validate_student_paper(
        db=db,
        file_path=saved["storage_path"],
        selected_subject_name=cleaned_subj,
        original_filename=saved["original_filename"],
    )

    if not outcome.accepted_for_review:
        _remove_file_quietly(saved["storage_path"])
        code_map = {
            "duplicate": status.HTTP_409_CONFLICT,
            "invalid_pdf": status.HTTP_400_BAD_REQUEST,
            "unsupported_subject": status.HTTP_400_BAD_REQUEST,
            "subject_mismatch": status.HTTP_400_BAD_REQUEST,
            "unrelated": status.HTTP_400_BAD_REQUEST,
        }
        raise HTTPException(
            status_code=code_map.get(outcome.validation_status, status.HTTP_400_BAD_REQUEST),
            detail={
                "error_code": outcome.validation_status,
                "detected_subject": outcome.detected_subject,
                "confidence": outcome.confidence,
                "message": outcome.message,
            },
        )

    final_title = (
        (title or "").strip()
        or f"Class 12 {cleaned_subj} — {exam_clean} ({academic_year})"
    )[:220]

    sub = QuestionPaperSubmission(
        student_id=current_user.id,
        subject_id=subj_row.id,
        subject_name=cleaned_subj,
        academic_year=academic_year,
        class_level=12,
        exam_type=exam_clean,
        title=final_title,
        description=(description or "").strip()[:1500],
        original_filename=saved["original_filename"],
        stored_filename=saved["stored_filename"],
        file_path=saved["storage_path"],
        file_size_bytes=saved["file_size_bytes"],
        file_hash=outcome.file_hash,
        extracted_text=outcome.extracted_text[:8000] if outcome.extracted_text else None,
        detected_subject=outcome.detected_subject,
        detected_class=outcome.detected_class,
        validation_status=outcome.validation_status,
        validation_confidence=outcome.confidence,
        validation_message=outcome.message,
        submission_status="pending_review",
    )
    db.add(sub)
    db.flush()

    # Persistent notification for the student
    db.add(
        Notification(
            recipient_id=current_user.id,
            notification_type="paper_submitted",
            title="Submission Received",
            message=(
                f"Your {cleaned_subj} ({academic_year}) question paper has been received "
                "and is pending administrator review."
            ),
            entity_type="question_paper_submission",
            entity_id=sub.id,
        )
    )

    # Persistent notification for EVERY active administrator
    admins = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        .all()
    )
    admin_msg = (
        f"Student: {current_user.full_name}\n"
        f"Subject: {cleaned_subj}\n"
        f"Academic Year: {academic_year}\n"
        f"Exam Type: {exam_clean}\n\n"
        "A new question paper requires your review."
    )
    for adm in admins:
        db.add(
            Notification(
                recipient_id=adm.id,
                notification_type="paper_submitted",
                title="New Question Paper Submitted",
                message=admin_msg,
                entity_type="question_paper_submission",
                entity_id=sub.id,
            )
        )

    db.commit()
    db.refresh(sub)

    log_audit(
        db,
        current_user.id,
        "student_paper_submitted",
        "question_paper_submission",
        sub.id,
        {
            "subject": cleaned_subj,
            "academic_year": academic_year,
            "exam_type": exam_clean,
            "validation_status": outcome.validation_status,
        },
        request,
    )

    return _serialize_submission(sub)


@router.get("/my-submissions")
def my_submissions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    rows = (
        db.query(QuestionPaperSubmission)
        .filter(QuestionPaperSubmission.student_id == current_user.id)
        .order_by(QuestionPaperSubmission.created_at.desc())
        .all()
    )
    return [_serialize_submission(r) for r in rows]


@router.get("/my-submissions/{submission_id}/file")
def download_own_submission_pdf(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    sub = (
        db.query(QuestionPaperSubmission)
        .filter(
            QuestionPaperSubmission.id == submission_id,
            QuestionPaperSubmission.student_id == current_user.id,
        )
        .first()
    )
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    path = Path(sub.file_path).resolve()
    if not str(path).startswith(str(settings.upload_path.resolve())) or not path.exists():
        raise HTTPException(status_code=404, detail="PDF file is unavailable.")
    return FileResponse(str(path), media_type="application/pdf", filename=sub.original_filename)


@router.get("/repository")
def list_approved_repository(
    subject_id: int | None = None,
    academic_year: int | None = None,
    exam_type: str | None = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    """Central approved question-paper repository accessible to all authenticated students & admins."""
    q = db.query(QuestionPaper).filter(
        QuestionPaper.class_level == 12,
        QuestionPaper.extraction_status.in_(["processed", "reviewed", "approved"]),
    )
    if subject_id is not None:
        q = q.filter(QuestionPaper.subject_id == subject_id)
    if academic_year is not None:
        q = q.filter(QuestionPaper.academic_year == academic_year)
    if exam_type and exam_type.strip():
        et = exam_type.strip().lower()
        q = q.filter(QuestionPaper.paper_type.ilike(f"%{et}%"))

    rows = q.order_by(QuestionPaper.academic_year.desc(), QuestionPaper.created_at.desc()).all()
    subjects = {s.id: s.name for s in db.query(Subject).all()}

    return [
        {
            "id": p.id,
            "title": p.title,
            "subject_id": p.subject_id,
            "subject_name": subjects.get(p.subject_id, ""),
            "academic_year": p.academic_year,
            "exam_type": p.paper_type,
            "source_reference": p.source_reference,
            "original_filename": p.original_filename,
            "file_size_bytes": p.file_size_bytes,
            "is_demo": p.is_demo,
            "has_pdf": bool(p.stored_file_path and Path(p.stored_file_path).exists()),
            "download_url": (
                f"/api/v1/question-papers/repository/{p.id}/file"
                if p.stored_file_path and Path(p.stored_file_path).exists()
                else None
            ),
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in rows
    ]


@router.get("/repository/{paper_id}/file")
def download_repository_pdf(
    paper_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    p = (
        db.query(QuestionPaper)
        .filter(
            QuestionPaper.id == paper_id,
            QuestionPaper.extraction_status.in_(["processed", "reviewed", "approved"]),
        )
        .first()
    )
    if not p or not p.stored_file_path:
        raise HTTPException(status_code=404, detail="Repository PDF not found.")

    path = Path(p.stored_file_path).resolve()
    allowed_roots = [settings.upload_path.resolve(), (Path(__file__).resolve().parent.parent.parent / "data").resolve()]
    if not any(str(path).startswith(str(root)) for root in allowed_roots) or not path.exists():
        raise HTTPException(status_code=404, detail="Stored PDF file is unavailable.")
    return FileResponse(str(path), media_type="application/pdf", filename=p.original_filename or path.name)
