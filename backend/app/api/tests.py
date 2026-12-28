"""Test generation, exam session, autosave, handwritten OCR upload, submission, and results."""

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.ai.ai_service import get_ai_configuration_status
from app.ai.answer_key_service import ensure_descriptive_ai_rubric, ensure_mcq_answer_key
from app.ai.evaluator import evaluate_answer
from app.ai.image_preprocess import preprocess_handwritten_pages
from app.ai.ocr_service import extract_text_from_uploaded_answer
from app.api.deps import get_current_user, require_student
from app.config import settings
from app.core.uploads import ALLOWED_ANSWER_EXTENSIONS, save_validated_upload
from app.database import get_db
from app.models.curriculum import Chapter, Subject
from app.models.evaluation import Evaluation, EvaluationPoint
from app.models.exam import AnswerImage, StudentAnswer, Test, TestQuestion
from app.models.question import Question, QuestionOption
from app.models.user import User
from app.schemas import GenerateTestRequest, SaveAnswerRequest, SubmitTestRequest, VerifyOCRRequest
from app.services.analytics_service import get_motivational_tier, record_test_completion
from app.services.test_generator import generate_student_test

router = APIRouter(prefix="/tests", tags=["Examinations"])


def _get_student_test(db: Session, test_id: int, student_id: int) -> Test:
    test = (
        db.query(Test)
        .options(
            joinedload(Test.test_questions)
            .joinedload(TestQuestion.question)
            .joinedload(Question.options),
            joinedload(Test.answers).joinedload(StudentAnswer.images),
        )
        .filter(Test.id == test_id, Test.student_id == student_id)
        .first()
    )
    if not test:
        raise HTTPException(status_code=404, detail="Test not found.")
    return test


@router.post("/generate")
def generate_test(
    payload: GenerateTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = generate_student_test(
        db=db,
        student_id=current_user.id,
        subject_id=payload.subject_id,
        selection_mode=payload.selection_mode,
        chapter_id=payload.chapter_id,
        topic_id=payload.topic_id,
        attempt_mode=payload.attempt_mode,
        difficulty=payload.difficulty,
        question_types=payload.question_types,
        marks_filter=payload.marks_filter,
        num_questions=payload.num_questions,
        target_total_marks=payload.target_total_marks,
        is_timed=payload.is_timed,
        duration_minutes=payload.duration_minutes,
        title=payload.title,
    )
    return {
        "id": test.id,
        "title": test.title,
        "total_marks": test.total_marks,
        "is_timed": test.is_timed,
        "duration_seconds": test.duration_seconds,
        "attempt_mode": test.attempt_mode,
        "status": test.status,
    }


@router.get("")
def list_tests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    tests = (
        db.query(Test)
        .filter(Test.student_id == current_user.id)
        .order_by(Test.created_at.desc())
        .all()
    )
    subjects = {s.id: s for s in db.query(Subject).all()}
    return [
        {
            "id": t.id,
            "title": t.title,
            "subject_id": t.subject_id,
            "subject_name": subjects[t.subject_id].name if t.subject_id in subjects else "",
            "accent_color": subjects[t.subject_id].accent_color if t.subject_id in subjects else "#3b82f6",
            "selection_mode": t.selection_mode,
            "attempt_mode": t.attempt_mode,
            "difficulty": t.difficulty,
            "status": t.status,
            "total_marks": t.total_marks,
            "obtained_marks": t.obtained_marks,
            "percentage": round(t.percentage, 1),
            "time_taken_seconds": t.time_taken_seconds,
            "started_at": t.started_at.isoformat() if t.started_at else None,
            "submitted_at": t.submitted_at.isoformat() if t.submitted_at else None,
        }
        for t in tests
    ]


@router.get("/{test_id}")
def get_test_session(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = _get_student_test(db, test_id, current_user.id)
    subject = db.query(Subject).filter(Subject.id == test.subject_id).first()
    chapters = {c.id: c.name for c in db.query(Chapter).filter(Chapter.subject_id == test.subject_id).all()}
    ans_by_slot = {a.test_question_id: a for a in test.answers if a.test_question_id is not None}
    ans_by_q = {a.question_id: a for a in test.answers if a.test_question_id is None}

    questions_out = []
    for tq in sorted(test.test_questions, key=lambda x: x.order_index):
        q = tq.question
        ans = ans_by_slot.get(tq.id) or ans_by_q.get(q.id)
        questions_out.append(
            {
                "id": q.id,
                "test_question_id": tq.id,
                "order_index": tq.order_index,
                "question_text": q.question_text,
                "question_type": q.question_type,
                "marks": q.marks,
                "difficulty": q.difficulty,
                "chapter_name": chapters.get(q.chapter_id, ""),
                "academic_year": q.academic_year,
                "source_reference": q.source_reference,
                "case_passage": q.case_passage,
                "is_demo": q.is_demo,
                "has_diagram_or_equation": q.has_diagram_or_equation,
                # Never expose is_correct during active exam! Include canonical option id for order-independent grading.
                "options": [
                    {"id": o.id, "option_label": o.option_label, "option_text": o.option_text}
                    for o in sorted(q.options, key=lambda x: x.option_label)
                ],
                "saved_answer": {
                    "id": ans.id,
                    "answer_mode": ans.answer_mode,
                    "selected_option_label": ans.selected_option_label,
                    "typed_answer": ans.typed_answer,
                    "ocr_verified_text": ans.ocr_verified_text,
                    "is_flagged_for_review": ans.is_flagged_for_review,
                    "images": [
                        {
                            "id": img.id,
                            "original_filename": img.original_filename,
                            "mime_type": img.mime_type,
                            "file_size_bytes": img.file_size_bytes,
                            "ocr_engine_used": img.ocr_engine_used,
                            "ocr_extracted_text": img.ocr_extracted_text,
                            "ocr_confidence": img.ocr_confidence,
                            "ocr_status": img.ocr_status,
                            "preprocessing_notes": img.preprocessing_notes,
                            "preview_url": f"/api/v1/tests/answer-images/{img.id}/file",
                        }
                        for img in ans.images
                    ],
                }
                if ans
                else None,
            }
        )

    return {
        "id": test.id,
        "title": test.title,
        "subject_id": test.subject_id,
        "subject_name": subject.name if subject else "",
        "status": test.status,
        "attempt_mode": test.attempt_mode,
        "is_timed": test.is_timed,
        "duration_seconds": test.duration_seconds,
        "total_marks": test.total_marks,
        "started_at": test.started_at.isoformat() if test.started_at else None,
        "questions": questions_out,
    }


def _resolve_option_label(db: Session, question_id: int, payload) -> str | None:
    """Resolve canonical option_label from selected_option_id, label, or text (never compares against question_id)."""
    if getattr(payload, "selected_option_id", None) is not None:
        opt = (
            db.query(QuestionOption)
            .filter(
                QuestionOption.id == payload.selected_option_id,
                QuestionOption.question_id == question_id,
            )
            .first()
        )
        if opt:
            return opt.option_label.strip().upper()
    if payload.selected_option_label is not None and payload.selected_option_label.strip():
        return payload.selected_option_label.strip().upper()
    if getattr(payload, "selected_option_text", None):
        target = " ".join(payload.selected_option_text.strip().lower().split())
        opts = db.query(QuestionOption).filter(QuestionOption.question_id == question_id).all()
        for o in opts:
            if " ".join((o.option_text or "").strip().lower().split()) == target:
                return o.option_label.strip().upper()
    return None


def _upsert_answer_slot(db: Session, test_id: int, student_id: int, payload: SaveAnswerRequest) -> StudentAnswer:
    if payload.test_question_id is not None:
        tq_row = (
            db.query(TestQuestion)
            .filter(TestQuestion.id == payload.test_question_id, TestQuestion.test_id == test_id)
            .first()
        )
        if not tq_row:
            raise HTTPException(status_code=400, detail="Question instance does not belong to this test.")
        ans = (
            db.query(StudentAnswer)
            .filter(StudentAnswer.test_id == test_id, StudentAnswer.test_question_id == tq_row.id)
            .first()
        )
        if not ans:
            ans = StudentAnswer(
                test_id=test_id,
                test_question_id=tq_row.id,
                question_id=tq_row.question_id,
                student_id=student_id,
            )
            db.add(ans)
    else:
        tq_row = (
            db.query(TestQuestion)
            .filter(TestQuestion.test_id == test_id, TestQuestion.question_id == payload.question_id)
            .order_by(TestQuestion.order_index.asc())
            .first()
        )
        if not tq_row:
            raise HTTPException(status_code=400, detail="Question does not belong to this test.")
        ans = (
            db.query(StudentAnswer)
            .filter(StudentAnswer.test_id == test_id, StudentAnswer.test_question_id == tq_row.id)
            .first()
        )
        if not ans:
            ans = (
                db.query(StudentAnswer)
                .filter(
                    StudentAnswer.test_id == test_id,
                    StudentAnswer.question_id == payload.question_id,
                    StudentAnswer.test_question_id.is_(None),
                )
                .first()
            )
        if not ans:
            ans = StudentAnswer(
                test_id=test_id,
                test_question_id=tq_row.id,
                question_id=payload.question_id,
                student_id=student_id,
            )
            db.add(ans)

    ans.answer_mode = payload.answer_mode
    resolved_label = _resolve_option_label(db, tq_row.question_id, payload)
    if resolved_label is not None:
        ans.selected_option_label = resolved_label
    if payload.typed_answer is not None:
        ans.typed_answer = payload.typed_answer
    if payload.ocr_verified_text is not None:
        ans.ocr_verified_text = payload.ocr_verified_text
    ans.is_flagged_for_review = payload.is_flagged_for_review
    ans.time_spent_seconds = payload.time_spent_seconds
    ans.saved_at = datetime.now(timezone.utc)
    return ans


@router.put("/{test_id}/answers")
def save_answer(
    test_id: int,
    payload: SaveAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = db.query(Test).filter(Test.id == test_id, Test.student_id == current_user.id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Test not found.")
    if test.status != "in_progress":
        raise HTTPException(status_code=400, detail="This test has already been submitted.")

    ans = _upsert_answer_slot(db, test_id, current_user.id, payload)
    db.commit()
    db.refresh(ans)
    return {
        "answer_id": ans.id,
        "test_question_id": ans.test_question_id,
        "question_id": ans.question_id,
        "selected_option_label": ans.selected_option_label,
        "saved_at": ans.saved_at.isoformat(),
    }


@router.post("/{test_id}/questions/{question_id}/upload-handwritten")
async def upload_handwritten_answer(
    test_id: int,
    question_id: int,
    test_question_id: int | None = None,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = db.query(Test).filter(Test.id == test_id, Test.student_id == current_user.id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Test not found.")
    if test.status != "in_progress":
        raise HTTPException(status_code=400, detail="Cannot upload images after submission.")

    tq_q = db.query(TestQuestion).filter(TestQuestion.test_id == test_id)
    if test_question_id is not None:
        tq_row = tq_q.filter(TestQuestion.id == test_question_id).first()
    else:
        tq_row = tq_q.filter(TestQuestion.question_id == question_id).order_by(TestQuestion.order_index.asc()).first()
    if not tq_row:
        raise HTTPException(status_code=400, detail="Question does not belong to this test.")

    saved_meta = await save_validated_upload(
        file=file,
        subdir=f"answers/student_{current_user.id}",
        allowed_extensions=ALLOWED_ANSWER_EXTENSIONS,
    )

    # Create or fetch student answer record bound to this specific question slot
    ans = (
        db.query(StudentAnswer)
        .filter(StudentAnswer.test_id == test_id, StudentAnswer.test_question_id == tq_row.id)
        .first()
    )
    if not ans:
        ans = StudentAnswer(
            test_id=test_id,
            test_question_id=tq_row.id,
            question_id=tq_row.question_id,
            student_id=current_user.id,
            answer_mode="handwritten",
        )
        db.add(ans)
        db.flush()
    else:
        ans.answer_mode = "hybrid" if ans.typed_answer else "handwritten"

    # Run real OpenCV multi-page preprocessing + multi-engine OCR (Gemini Vision -> PaddleOCR -> Tesseract)
    preprocessed_dir = str(settings.upload_path / f"answers/student_{current_user.id}/processed")
    pre_notes = None
    pre_path = None
    ocr_res = {
        "engine": "unavailable",
        "text": "",
        "confidence": 0.0,
        "status": "manual_required",
        "page_count": 0,
        "warnings": [],
        "message": "Uploaded safely. Please verify your answer text.",
    }
    try:
        pre = preprocess_handwritten_pages(saved_meta["storage_path"], preprocessed_dir)
        pre_path = pre["preprocessed_path"]
        pre_notes = pre["notes"]
        ocr_res = extract_text_from_uploaded_answer(pre["pages"])
    except Exception as exc:
        pre_notes = {"error": str(exc)}
        ocr_res["status"] = "failed"
        ocr_res["message"] = f"Preprocessing could not run: {exc}. Please enter your answer manually."

    img = AnswerImage(
        student_answer_id=ans.id,
        student_id=current_user.id,
        original_filename=saved_meta["original_filename"],
        stored_filename=saved_meta["stored_filename"],
        storage_path=saved_meta["storage_path"],
        preprocessed_path=pre_path,
        mime_type=saved_meta["mime_type"],
        file_size_bytes=saved_meta["file_size_bytes"],
        ocr_engine_used=ocr_res["engine"],
        ocr_extracted_text=ocr_res["text"],
        ocr_confidence=ocr_res["confidence"],
        ocr_status=ocr_res["status"],
        preprocessing_notes=pre_notes,
    )
    db.add(img)
    # IMPORTANT: Do NOT auto-populate ans.ocr_verified_text on upload!
    # Extracted text is ONLY passed into strict marking-scheme evaluation AFTER
    # the student explicitly reviews/edits and clicks 'Confirm OCR Text'.
    db.commit()
    db.refresh(img)

    return {
        "id": img.id,
        "original_filename": img.original_filename,
        "mime_type": img.mime_type,
        "file_size_bytes": img.file_size_bytes,
        "ocr_engine_used": img.ocr_engine_used,
        "ocr_extracted_text": img.ocr_extracted_text,
        "ocr_confidence": img.ocr_confidence,
        "ocr_status": img.ocr_status,
        "page_count": ocr_res.get("page_count", 1),
        "warnings": ocr_res.get("warnings", []),
        "fallback_reason": ocr_res.get("fallback_reason"),
        "message": ocr_res.get("message", ""),
        "preprocessing_notes": img.preprocessing_notes,
        "preview_url": f"/api/v1/tests/answer-images/{img.id}/file",
    }


@router.get("/answer-images/{image_id}/file")
def serve_private_answer_image(
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    img = db.query(AnswerImage).filter(AnswerImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    if img.student_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied to private answer image.")
    path = Path(img.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found.")
    return FileResponse(str(path), media_type=img.mime_type, filename=img.original_filename)


@router.put("/answer-images/{image_id}/verify-ocr")
def verify_ocr_text(
    image_id: int,
    payload: VerifyOCRRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    img = db.query(AnswerImage).filter(AnswerImage.id == image_id, AnswerImage.student_id == current_user.id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Answer image not found.")
    ans = db.query(StudentAnswer).filter(StudentAnswer.id == img.student_answer_id).first()
    if not ans:
        raise HTTPException(status_code=404, detail="Associated answer not found.")
    ans.ocr_verified_text = payload.ocr_verified_text.strip()
    img.ocr_status = "edited"
    db.commit()
    return {"message": "Verified OCR text saved.", "ocr_verified_text": ans.ocr_verified_text}


@router.delete("/answer-images/{image_id}")
def delete_answer_image(
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    img = db.query(AnswerImage).filter(AnswerImage.id == image_id, AnswerImage.student_id == current_user.id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Answer image not found.")
    ans = db.query(StudentAnswer).filter(StudentAnswer.id == img.student_answer_id).first()
    test = db.query(Test).filter(Test.id == ans.test_id).first() if ans else None
    if test and test.status != "in_progress":
        raise HTTPException(status_code=400, detail="Cannot remove images from a submitted test.")

    for p_str in (img.storage_path, img.preprocessed_path):
        if p_str:
            p = Path(p_str)
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
    db.delete(img)
    db.commit()
    return {"message": "Answer image removed."}


@router.post("/{test_id}/submit")
def submit_test(
    test_id: int,
    payload: SubmitTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = (
        db.query(Test)
        .options(
            joinedload(Test.test_questions)
            .joinedload(TestQuestion.question)
            .joinedload(Question.options),
            joinedload(Test.test_questions)
            .joinedload(TestQuestion.question)
            .joinedload(Question.marking_scheme),
            joinedload(Test.answers),
        )
        .filter(Test.id == test_id, Test.student_id == current_user.id)
        .first()
    )
    if not test:
        raise HTTPException(status_code=404, detail="Test not found.")
    if test.status == "evaluated":
        return {"test_id": test.id, "status": "evaluated", "message": "Test already evaluated."}

    # Persist any final unsaved answers included atomically in the submit payload
    if payload.answers:
        for ans_payload in payload.answers:
            _upsert_answer_slot(db, test_id, current_user.id, ans_payload)
        db.commit()
        db.expire_all()
        test = (
            db.query(Test)
            .options(
                joinedload(Test.test_questions)
                .joinedload(TestQuestion.question)
                .joinedload(Question.options),
                joinedload(Test.test_questions)
                .joinedload(TestQuestion.question)
                .joinedload(Question.marking_scheme),
                joinedload(Test.answers),
            )
            .filter(Test.id == test_id, Test.student_id == current_user.id)
            .first()
        )

    ans_by_slot = {a.test_question_id: a for a in test.answers if a.test_question_id is not None}
    ans_by_q = {a.question_id: a for a in test.answers if a.test_question_id is None}
    total_marks = 0.0
    obtained_marks = 0.0
    correct_mcq = 0
    incorrect_mcq = 0
    unanswered_mcq = 0
    pending_review_mcq = 0
    desc_obt = 0.0
    desc_max = 0.0
    created_evals: list[Evaluation] = []

    for tq in sorted(test.test_questions, key=lambda x: x.order_index):
        q = tq.question
        ans = ans_by_slot.get(tq.id) or ans_by_q.get(q.id)
        if not ans:
            ans = StudentAnswer(
                test_id=test.id,
                test_question_id=tq.id,
                question_id=q.id,
                student_id=current_user.id,
                answer_mode="mcq" if q.question_type == "mcq" else "typed",
            )
            db.add(ans)
            db.flush()
        elif ans.test_question_id is None:
            ans.test_question_id = tq.id
            db.flush()

        # Prefer student-verified OCR text when present, otherwise typed answer
        effective_text = (ans.ocr_verified_text or "").strip() or (ans.typed_answer or "").strip()
        if ans.ocr_verified_text and ans.typed_answer and ans.ocr_verified_text.strip() != ans.typed_answer.strip():
            effective_text = f"{ans.typed_answer.strip()}\n{ans.ocr_verified_text.strip()}"

        # Automatically solve & cache answer key / proposed rubric once if missing (Gemini when configured)
        if q.question_type == "mcq":
            ensure_mcq_answer_key(db, q)
        elif not q.marking_scheme or not q.marking_scheme.points:
            ensure_descriptive_ai_rubric(db, q)

        eval_result = evaluate_answer(q, ans.selected_option_label, effective_text)
        total_marks += eval_result["max_marks"]
        obtained_marks += eval_result["awarded_marks"]

        if q.question_type == "mcq":
            if eval_result.get("ai_status") == "no_answer_key":
                pending_review_mcq += 1
            elif eval_result.get("is_unanswered"):
                unanswered_mcq += 1
            elif eval_result["is_correct"]:
                correct_mcq += 1
            else:
                incorrect_mcq += 1
        else:
            desc_obt += eval_result["awarded_marks"]
            desc_max += eval_result["max_marks"]

        existing_ev = db.query(Evaluation).filter(Evaluation.student_answer_id == ans.id).first()
        if existing_ev:
            db.delete(existing_ev)
            db.flush()

        ev = Evaluation(
            student_answer_id=ans.id,
            question_id=q.id,
            test_id=test.id,
            max_marks=eval_result["max_marks"],
            awarded_marks=eval_result["awarded_marks"],
            is_correct=eval_result["is_correct"],
            evaluation_method=eval_result["evaluation_method"],
            provider_used=eval_result["provider_used"],
            confidence=eval_result["confidence"],
            needs_manual_review=eval_result["needs_manual_review"],
            review_reason=eval_result["review_reason"],
            incorrect_concepts=eval_result["incorrect_concepts"],
            explanation=eval_result["explanation"],
            suggested_answer=eval_result["suggested_answer"],
        )
        db.add(ev)
        db.flush()

        for pr in eval_result["point_results"]:
            db.add(
                EvaluationPoint(
                    evaluation_id=ev.id,
                    marking_point_id=pr["marking_point_id"],
                    point_description=pr["point_description"],
                    max_marks=pr["max_marks"],
                    awarded_marks=pr["awarded_marks"],
                    achieved=pr["achieved"],
                    feedback=pr["feedback"],
                    matched_phrase=pr["matched_phrase"],
                )
            )
        created_evals.append(ev)

    percentage = round((obtained_marks / total_marks * 100.0), 2) if total_marks > 0 else 0.0
    test.total_marks = round(total_marks, 2)
    test.obtained_marks = round(obtained_marks, 2)
    test.percentage = percentage
    test.correct_mcq_count = correct_mcq
    test.incorrect_mcq_count = incorrect_mcq
    test.descriptive_marks_obtained = round(desc_obt, 2)
    test.descriptive_marks_total = round(desc_max, 2)
    test.time_taken_seconds = max(0, payload.time_taken_seconds)
    test.status = "evaluated"
    test.submitted_at = datetime.now(timezone.utc)
    db.commit()

    newly_unlocked = record_test_completion(db, test, created_evals)
    tier = get_motivational_tier(percentage)

    return {
        "test_id": test.id,
        "status": "evaluated",
        "obtained_marks": test.obtained_marks,
        "total_marks": test.total_marks,
        "percentage": test.percentage,
        "correct_mcq_count": correct_mcq,
        "incorrect_mcq_count": incorrect_mcq,
        "unanswered_mcq_count": unanswered_mcq,
        "pending_review_mcq_count": pending_review_mcq,
        "motivational_tier": tier,
        "newly_unlocked_achievements": newly_unlocked,
    }


@router.get("/{test_id}/results")
def get_test_results(
    test_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_student),
):
    test = _get_student_test(db, test_id, current_user.id)
    if test.status != "evaluated":
        raise HTTPException(status_code=400, detail="Test has not been submitted yet.")

    subject = db.query(Subject).filter(Subject.id == test.subject_id).first()
    chapters = {c.id: c.name for c in db.query(Chapter).filter(Chapter.subject_id == test.subject_id).all()}

    evals = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.point_results))
        .filter(Evaluation.test_id == test.id)
        .all()
    )
    eval_by_ans = {e.student_answer_id: e for e in evals}
    eval_by_q = {e.question_id: e for e in evals}
    ans_by_slot = {a.test_question_id: a for a in test.answers if a.test_question_id is not None}
    ans_by_q = {a.question_id: a for a in test.answers if a.test_question_id is None}

    # Compare with previous attempt in same subject (if any)
    prev_test = (
        db.query(Test)
        .filter(
            Test.student_id == current_user.id,
            Test.subject_id == test.subject_id,
            Test.status == "evaluated",
            Test.id != test.id,
            Test.submitted_at < test.submitted_at,
        )
        .order_by(Test.submitted_at.desc())
        .first()
    )

    chapter_stats: dict[str, dict] = {}
    review_items = []
    for tq in sorted(test.test_questions, key=lambda x: x.order_index):
        q = tq.question
        ans = ans_by_slot.get(tq.id) or ans_by_q.get(q.id)
        ev = (eval_by_ans.get(ans.id) if ans else None) or eval_by_q.get(q.id)
        cname = chapters.get(q.chapter_id, "General")
        cs = chapter_stats.setdefault(cname, {"chapter_name": cname, "obtained": 0.0, "max": 0.0})
        cs["max"] += float(ev.max_marks if ev else q.marks)
        cs["obtained"] += float(ev.awarded_marks if ev else 0.0)

        student_display = ""
        if q.question_type == "mcq":
            student_display = ans.selected_option_label if (ans and ans.selected_option_label) else "Not answered"
        else:
            student_display = (
                (ans.ocr_verified_text or ans.typed_answer or "").strip() if ans else ""
            ) or "Not answered"

        point_results = [
            {
                "description": pr.point_description,
                "max_marks": pr.max_marks,
                "awarded_marks": pr.awarded_marks,
                "achieved": pr.achieved,
                "feedback": pr.feedback,
            }
            for pr in (ev.point_results if ev else [])
        ]
        correct_points_identified = [pr["description"] for pr in point_results if pr["achieved"]]
        missing_points = [pr["description"] for pr in point_results if not pr["achieved"]]

        method = ev.evaluation_method if ev else ""
        provider = ev.provider_used if ev else ""
        ak_source = (getattr(q, "answer_key_source", None) or "NONE").upper()
        if q.question_type != "mcq" and q.marking_scheme and q.marking_scheme.scheme_source:
            ak_source = q.marking_scheme.scheme_source.upper()
        if method == "ai_generated_mcq" or ak_source == "AI_GENERATED":
            eval_source_label = "AI-Generated (Gemini)"
        elif ak_source == "ADMIN_VERIFIED":
            eval_source_label = "Admin Verified"
        elif method == "hybrid_llm_rubric":
            eval_source_label = f"External AI ({provider}) + Official Rubric"
        elif method == "ai_assisted_no_official_rubric":
            eval_source_label = f"AI-Assisted ({provider}) — Proposed Rubric"
        elif method == "numerical_engine":
            eval_source_label = "Scientific Numerical Evaluation Engine"
        elif method == "exact_mcq":
            eval_source_label = "Official Answer Key" if not (ev and ev.needs_manual_review) else "Pending Review"
        elif method == "pending_manual_review":
            eval_source_label = "Pending Teacher/Admin Review"
        else:
            eval_source_label = "Local Deterministic Rubric (Fallback)"

        review_items.append(
            {
                "question_id": q.id,
                "test_question_id": tq.id,
                "order_index": tq.order_index,
                "question_text": q.question_text,
                "question_type": q.question_type,
                "chapter_name": cname,
                "marks": q.marks,
                "is_demo": q.is_demo,
                "student_answer": student_display,
                "expected_answer": ev.suggested_answer if ev else "",
                "awarded_marks": ev.awarded_marks if ev else 0.0,
                "max_marks": ev.max_marks if ev else float(q.marks),
                "is_correct": ev.is_correct if ev else False,
                "confidence": ev.confidence if ev else 0.0,
                "needs_manual_review": ev.needs_manual_review if ev else False,
                "review_reason": ev.review_reason if ev else None,
                "evaluation_method": method,
                "evaluation_source_label": eval_source_label,
                "answer_key_source": ak_source,
                "answer_key_confidence": getattr(q, "answer_key_confidence", None),
                "provider_used": provider,
                "correct_points_identified": correct_points_identified,
                "missing_points": missing_points,
                "incorrect_concepts": ev.incorrect_concepts if ev else [],
                "explanation": ev.explanation if ev else "",
                "point_results": point_results,
            }
        )

    chapter_perf = [
        {
            "chapter_name": v["chapter_name"],
            "obtained": round(v["obtained"], 2),
            "max": round(v["max"], 2),
            "percentage": round((v["obtained"] / v["max"] * 100.0) if v["max"] > 0 else 0.0, 1),
        }
        for v in chapter_stats.values()
    ]

    # Recompute accurate MCQ breakdown dynamically from persisted evaluations
    # (ensures legacy history rows NEVER falsely label missing-key or unanswered MCQs as 'wrong'!)
    accurate_correct_mcq = 0
    accurate_incorrect_mcq = 0
    accurate_unanswered_mcq = 0
    accurate_pending_mcq = 0
    for item in review_items:
        if item["question_type"] != "mcq":
            continue
        if item["answer_key_source"] == "PENDING_REVIEW" or "answer key pdf has not been imported" in (item["review_reason"] or "").lower():
            accurate_pending_mcq += 1
        elif item["student_answer"] == "Not answered":
            accurate_unanswered_mcq += 1
        elif item["is_correct"]:
            accurate_correct_mcq += 1
        else:
            accurate_incorrect_mcq += 1

    return {
        "test_id": test.id,
        "title": test.title,
        "subject_id": test.subject_id,
        "subject_name": subject.name if subject else "",
        "attempt_mode": test.attempt_mode,
        "obtained_marks": test.obtained_marks,
        "total_marks": test.total_marks,
        "percentage": round(test.percentage, 1),
        "previous_percentage": round(prev_test.percentage, 1) if prev_test else None,
        "improvement_delta": round(test.percentage - prev_test.percentage, 1) if prev_test else None,
        "correct_mcq_count": accurate_correct_mcq,
        "incorrect_mcq_count": accurate_incorrect_mcq,
        "unanswered_mcq_count": accurate_unanswered_mcq,
        "pending_review_mcq_count": accurate_pending_mcq,
        "descriptive_marks_obtained": test.descriptive_marks_obtained,
        "descriptive_marks_total": test.descriptive_marks_total,
        "time_taken_seconds": test.time_taken_seconds,
        "submitted_at": test.submitted_at.isoformat() if test.submitted_at else None,
        "motivational_tier": get_motivational_tier(test.percentage),
        "ai_status": get_ai_configuration_status(),
        "chapter_performance": chapter_perf,
        "questions": review_items,
    }
