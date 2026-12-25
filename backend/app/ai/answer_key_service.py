"""AI-powered automatic answer-key & marking-rubric generation service.

Features:
- Independently solves MCQs lacking official CBSE answer keys using the configured LLM (Gemini).
- Tracks strict provenance: OFFICIAL | AI_GENERATED | ADMIN_VERIFIED | PENDING_REVIEW.
- Never labels AI-generated answers as official CBSE answers.
- Validates returned canonical option ID strictly against database options.
- Confidence policy (configurable via backend/.env):
    * >= ANSWER_KEY_HIGH_CONFIDENCE (default 0.85): save as AI_GENERATED, allow auto-grading.
    * >= ANSWER_KEY_MEDIUM_CONFIDENCE (default 0.65): run 2nd independent verification pass;
         promote to AI_GENERATED only if both passes agree on the exact same option ID,
         otherwise mark PENDING_REVIEW.
    * < ANSWER_KEY_MEDIUM_CONFIDENCE: do NOT guess, mark PENDING_REVIEW.
- Caches generated answer keys and rubrics using a SHA-256 content hash of the question
  and options so Gemini is NOT called repeatedly for unchanged questions.
- Generates proposed marking rubrics for descriptive questions without official schemes,
  clearly labeled AI_GENERATED (never OFFICIAL).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session, joinedload

from app.ai.llm_provider import get_llm_provider
from app.config import settings
from app.models.curriculum import Chapter, Subject, Topic
from app.models.question import MarkingPoint, MarkingScheme, Question, QuestionOption

TRUSTED_KEY_SOURCES = {"OFFICIAL", "ADMIN_VERIFIED", "AI_GENERATED"}


def compute_question_content_hash(question: Question) -> str:
    """Stable SHA-256 hash over question text and sorted option labels/texts."""
    opts = sorted(
        [(o.option_label.strip().upper(), (o.option_text or "").strip()) for o in (question.options or [])],
        key=lambda x: x[0],
    )
    payload = json.dumps(
        {
            "class_level": question.class_level,
            "q": (question.question_text or "").strip(),
            "type": question.question_type,
            "marks": question.marks,
            "case_passage": (question.case_passage or "").strip(),
            "options": opts,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _get_question_context(db: Session, question: Question) -> dict:
    subj = db.query(Subject).filter(Subject.id == question.subject_id).first()
    chap = db.query(Chapter).filter(Chapter.id == question.chapter_id).first()
    top = db.query(Topic).filter(Topic.id == question.topic_id).first() if question.topic_id else None
    return {
        "subject": subj.name if subj else "CBSE Class 12",
        "chapter": chap.name if chap else "",
        "topic": top.name if top else "",
    }


def _build_mcq_solver_prompt(question: Question, context: dict, independent_pass: bool = False) -> str:
    opts_json = [
        {"option_id": o.id, "label": o.option_label, "text": o.option_text}
        for o in sorted(question.options, key=lambda x: x.option_label)
    ]
    preamble = (
        "You are an independent second-opinion CBSE Class 12 subject expert verifying an MCQ. "
        "Carefully solve from first principles and eliminate every wrong option before choosing."
        if independent_pass
        else "You are an expert CBSE Class 12 subject teacher. Independently solve this multiple-choice "
        "question step by step."
    )
    context_lines = [
        f"Board/Level: CBSE Class {question.class_level}",
        f"Subject: {context['subject']}",
    ]
    if context["chapter"]:
        context_lines.append(f"Chapter: {context['chapter']}")
    if context["topic"]:
        context_lines.append(f"Topic: {context['topic']}")
    if question.case_passage:
        context_lines.append(f"Case Passage: {question.case_passage}")

    return (
        f"{preamble}\n"
        "Rules:\n"
        "- Select ONLY an `option_id` that EXACTLY matches one of the supplied options.\n"
        "- If the question is ambiguous, corrupted, incomplete, or relies on a missing diagram/figure, "
        "set confidence below 0.50 and explain why.\n"
        "- Provide concise, accurate scientific/mathematical/coding reasoning.\n\n"
        + "\n".join(context_lines)
        + f"\nQuestion ({question.marks} mark): {question.question_text}\n"
        f"Options: {json.dumps(opts_json, ensure_ascii=False)}\n\n"
        "Return valid JSON ONLY with this exact schema:\n"
        "{\n"
        '  "correct_option_id": int,\n'
        '  "correct_option_label": str,\n'
        '  "answer_text": str,\n'
        '  "reasoning": str,\n'
        '  "confidence": float\n'
        "}"
    )


def _validate_mcq_solver_response(question: Question, data: dict | None) -> tuple[bool, QuestionOption | None, float, str]:
    """Validate LLM output strictly against the question's actual database options."""
    if not isinstance(data, dict):
        return False, None, 0.0, "Malformed non-JSON response from AI provider."

    opt_by_id = {o.id: o for o in question.options}
    opt_by_lbl = {o.option_label.strip().upper(): o for o in question.options}

    raw_id = data.get("correct_option_id")
    matched_opt: QuestionOption | None = None
    if raw_id is not None:
        try:
            cand_id = int(raw_id)
            matched_opt = opt_by_id.get(cand_id)
        except (TypeError, ValueError):
            return False, None, 0.0, "Invalid non-integer correct_option_id returned by AI."
        if matched_opt is None:
            return False, None, 0.0, f"AI returned option_id={raw_id}, which does not exist among this question's options."

    raw_lbl = str(data.get("correct_option_label", "")).strip().upper()
    if matched_opt is None and raw_lbl:
        matched_opt = opt_by_lbl.get(raw_lbl)
    if matched_opt is None:
        return False, None, 0.0, "AI response did not identify a valid option from the supplied choices."

    # Guard against contradictory ID vs label
    if raw_id is not None and raw_lbl and matched_opt.option_label.strip().upper() != raw_lbl:
        return False, None, 0.0, "AI returned conflicting correct_option_id and correct_option_label."

    try:
        conf = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        return False, None, 0.0, "AI returned an invalid confidence score."
    conf = round(max(0.0, min(1.0, conf)), 2)

    reasoning = str(data.get("reasoning", "")).strip()
    if not reasoning:
        reasoning = f"Selected option {matched_opt.option_label}: {matched_opt.option_text}."
    return True, matched_opt, conf, reasoning


def ensure_mcq_answer_key(
    db: Session,
    question: Question,
    force_regenerate: bool = False,
) -> dict:
    """Ensure an MCQ has a validated, cached answer key (Official -> Admin Verified -> AI Generated).

    Never calls Gemini if a valid key already exists for the unchanged content hash.
    """
    if question.question_type != "mcq":
        return {"status": "not_mcq", "source": question.answer_key_source}

    content_hash = compute_question_content_hash(question)
    existing_correct = next((o for o in question.options if o.is_correct), None)
    hash_matches = bool(question.answer_key_content_hash and question.answer_key_content_hash == content_hash)

    # 1. Preserve OFFICIAL and ADMIN_VERIFIED keys unconditionally (zero API calls!)
    if existing_correct is not None and question.answer_key_source in ("OFFICIAL", "ADMIN_VERIFIED"):
        return {
            "status": "cached_trusted",
            "source": question.answer_key_source,
            "correct_option_id": existing_correct.id,
            "confidence": question.answer_key_confidence if question.answer_key_confidence is not None else 1.0,
            "api_called": False,
        }

    # Backfill legacy demo/official rows that already have is_correct=True
    if existing_correct is not None and question.answer_key_source in ("NONE", "", None):
        question.answer_key_source = "OFFICIAL"
        question.answer_key_confidence = 1.0
        question.answer_key_content_hash = content_hash
        db.commit()
        return {
            "status": "cached_official_backfilled",
            "source": "OFFICIAL",
            "correct_option_id": existing_correct.id,
            "confidence": 1.0,
            "api_called": False,
        }

    # 2. Reuse cached AI_GENERATED key if question & options have NOT changed
    if (
        not force_regenerate
        and existing_correct is not None
        and question.answer_key_source == "AI_GENERATED"
        and hash_matches
    ):
        return {
            "status": "cached_ai",
            "source": "AI_GENERATED",
            "correct_option_id": existing_correct.id,
            "confidence": question.answer_key_confidence,
            "api_called": False,
        }

    # 3. Avoid spamming Gemini repeatedly on an already-reviewed ambiguous question (unless forced or edited)
    if (
        not force_regenerate
        and existing_correct is None
        and question.answer_key_source == "PENDING_REVIEW"
        and hash_matches
        and question.answer_key_generated_at is not None
    ):
        return {
            "status": "cached_pending_review",
            "source": "PENDING_REVIEW",
            "reason": question.answer_key_reasoning,
            "confidence": question.answer_key_confidence,
            "api_called": False,
        }

    # 4. Call configured external AI provider (Gemini)
    provider = get_llm_provider()
    if provider is None:
        return {
            "status": "configuration_required",
            "source": "PENDING_REVIEW",
            "reason": (
                "External AI API is not configured. Set LLM_PROVIDER=gemini and GEMINI_API_KEY "
                "in backend/.env to automatically generate MCQ answer keys."
            ),
            "api_called": False,
        }

    if len(question.options) < 2:
        question.answer_key_source = "PENDING_REVIEW"
        question.answer_key_confidence = 0.0
        question.answer_key_reasoning = "Cannot solve MCQ: fewer than 2 options exist in database."
        question.answer_key_content_hash = content_hash
        question.answer_key_generated_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "invalid_options", "source": "PENDING_REVIEW", "api_called": False}

    context = _get_question_context(db, question)
    prompt1 = _build_mcq_solver_prompt(question, context, independent_pass=False)
    call1 = provider.evaluate_rubric_result(prompt1)
    if not call1.ok:
        return {
            "status": call1.status,
            "source": "PENDING_REVIEW",
            "reason": call1.error_message,
            "api_called": True,
        }

    ok1, opt1, conf1, reason1 = _validate_mcq_solver_response(question, call1.data)
    if not ok1 or opt1 is None:
        question.answer_key_source = "PENDING_REVIEW"
        question.answer_key_confidence = 0.0
        question.answer_key_reasoning = f"Rejected invalid AI response: {reason1}"
        question.answer_key_model = provider.model
        question.answer_key_content_hash = content_hash
        question.answer_key_generated_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "invalid_response", "source": "PENDING_REVIEW", "reason": reason1, "api_called": True}

    high_thr = settings.ANSWER_KEY_HIGH_CONFIDENCE
    med_thr = settings.ANSWER_KEY_MEDIUM_CONFIDENCE
    now = datetime.now(timezone.utc)

    # Reject low confidence — do NOT guess!
    if conf1 < med_thr:
        for o in question.options:
            o.is_correct = False
        question.answer_key_source = "PENDING_REVIEW"
        question.answer_key_confidence = conf1
        question.answer_key_reasoning = f"Low confidence ({conf1:.2f} < {med_thr:.2f}) — not auto-approved. {reason1}"
        question.answer_key_model = provider.model
        question.answer_key_content_hash = content_hash
        question.answer_key_generated_at = now
        db.commit()
        return {"status": "low_confidence", "source": "PENDING_REVIEW", "confidence": conf1, "api_called": True}

    final_opt = opt1
    final_conf = conf1
    final_reason = reason1

    # Medium confidence -> run second independent verification pass!
    if conf1 < high_thr:
        prompt2 = _build_mcq_solver_prompt(question, context, independent_pass=True)
        call2 = provider.evaluate_rubric_result(prompt2)
        if not call2.ok:
            for o in question.options:
                o.is_correct = False
            question.answer_key_source = "PENDING_REVIEW"
            question.answer_key_confidence = conf1
            question.answer_key_reasoning = (
                f"Medium confidence ({conf1:.2f}); second verification failed ({call2.status}). Marked PENDING_REVIEW."
            )
            question.answer_key_model = provider.model
            question.answer_key_content_hash = content_hash
            question.answer_key_generated_at = now
            db.commit()
            return {"status": "verification_failed", "source": "PENDING_REVIEW", "confidence": conf1, "api_called": True}

        ok2, opt2, conf2, reason2 = _validate_mcq_solver_response(question, call2.data)
        if not ok2 or opt2 is None or opt2.id != opt1.id or conf2 < med_thr:
            for o in question.options:
                o.is_correct = False
            question.answer_key_source = "PENDING_REVIEW"
            question.answer_key_confidence = round((conf1 + conf2) / 2.0, 2) if ok2 else conf1
            question.answer_key_reasoning = (
                f"Two independent AI passes disagreed or lacked confidence "
                f"(Pass 1: {opt1.option_label} @ {conf1:.2f}; "
                f"Pass 2: {opt2.option_label if opt2 else 'invalid'} @ {conf2:.2f}). Marked PENDING_REVIEW."
            )
            question.answer_key_model = provider.model
            question.answer_key_content_hash = content_hash
            question.answer_key_generated_at = now
            db.commit()
            return {"status": "verification_disagreement", "source": "PENDING_REVIEW", "api_called": True}

        final_conf = round((conf1 + conf2) / 2.0, 2)
        final_reason = f"[Verified across 2 independent passes] {reason1} Verification: {reason2}"

    # Persist validated AI_GENERATED answer key
    for o in question.options:
        o.is_correct = o.id == final_opt.id
    question.answer_key_source = "AI_GENERATED"
    question.answer_key_confidence = final_conf
    question.answer_key_reasoning = final_reason
    question.answer_key_model = provider.model
    question.answer_key_content_hash = content_hash
    question.answer_key_generated_at = now
    db.commit()

    return {
        "status": "generated",
        "source": "AI_GENERATED",
        "correct_option_id": final_opt.id,
        "correct_option_label": final_opt.option_label,
        "confidence": final_conf,
        "reasoning": final_reason,
        "api_called": True,
    }


def ensure_descriptive_ai_rubric(
    db: Session,
    question: Question,
    force_regenerate: bool = False,
) -> MarkingScheme | None:
    """Generate and cache a proposed AI marking rubric for descriptive questions without an official scheme.

    Always marks `scheme_source='AI_GENERATED'` (never 'OFFICIAL') and flags uncertain rubrics.
    """
    if question.question_type == "mcq":
        return None

    content_hash = compute_question_content_hash(question)
    existing = question.marking_scheme
    if existing and existing.points:
        if existing.scheme_source in ("OFFICIAL", "ADMIN_VERIFIED"):
            return existing
        if not force_regenerate and existing.content_hash == content_hash and existing.scheme_source == "AI_GENERATED":
            return existing

    provider = get_llm_provider()
    if provider is None:
        return None

    context = _get_question_context(db, question)
    prompt = (
        "You are a CBSE Class 12 board examiner creating a PROPOSED marking rubric because NO official "
        "CBSE marking scheme PDF is attached yet.\n"
        f"Subject: {context['subject']} | Chapter: {context['chapter']} | Topic: {context['topic']}\n"
        f"Question ({question.marks} marks, type={question.question_type}): {question.question_text}\n\n"
        "Create concise, scientifically accurate rubric points whose marks sum EXACTLY to the question's max marks.\n"
        "Return valid JSON ONLY:\n"
        "{\n"
        '  "expected_answer": str,\n'
        '  "explanation": str,\n'
        '  "partial_credit_allowed": bool,\n'
        '  "common_incorrect_statements": [str],\n'
        '  "confidence": float,\n'
        '  "points": [\n'
        '    {"description": str, "marks_allocated": float, "required_keywords": [str], "accepted_alternatives": [str], "concept_key": str}\n'
        "  ]\n"
        "}"
    )
    call = provider.evaluate_rubric_result(prompt)
    if not call.ok or not isinstance(call.data, dict):
        return None

    raw_points = call.data.get("points")
    expected_ans = str(call.data.get("expected_answer", "")).strip()
    if not isinstance(raw_points, list) or not raw_points or not expected_ans:
        return None

    try:
        conf = round(max(0.0, min(0.85, float(call.data.get("confidence", 0.7)))), 2)
    except (TypeError, ValueError):
        conf = 0.65

    valid_points = []
    total_alloc = 0.0
    for idx, rp in enumerate(raw_points, start=1):
        if not isinstance(rp, dict):
            continue
        try:
            alloc = float(rp.get("marks_allocated", 0.0))
        except (TypeError, ValueError):
            continue
        if alloc <= 0:
            continue
        desc = str(rp.get("description", "")).strip()
        if not desc:
            continue
        valid_points.append((idx, desc, alloc, rp))
        total_alloc += alloc

    if not valid_points or total_alloc <= 0:
        return None

    # Normalize marks so point allocations never exceed question.marks
    scale = float(question.marks) / total_alloc if abs(total_alloc - float(question.marks)) > 0.01 else 1.0

    scheme_src = "AI_GENERATED" if conf >= settings.ANSWER_KEY_MEDIUM_CONFIDENCE else "PENDING_REVIEW"
    if existing:
        db.query(MarkingPoint).filter(MarkingPoint.marking_scheme_id == existing.id).delete()
        scheme = existing
    else:
        scheme = MarkingScheme(question_id=question.id, official_answer=expected_ans)
        db.add(scheme)
        db.flush()

    scheme.official_answer = expected_ans
    scheme.explanation = str(call.data.get("explanation", "")).strip()
    scheme.partial_credit_allowed = bool(call.data.get("partial_credit_allowed", True))
    scheme.common_incorrect_statements = [
        str(x).strip() for x in (call.data.get("common_incorrect_statements") or []) if str(x).strip()
    ]
    scheme.source_reference = f"AI-generated proposed rubric ({provider.model}) — NOT an official CBSE marking scheme"
    scheme.scheme_source = scheme_src
    scheme.confidence = conf
    scheme.model_used = provider.model
    scheme.content_hash = content_hash

    for idx, desc, alloc, rp in valid_points:
        db.add(
            MarkingPoint(
                marking_scheme_id=scheme.id,
                point_order=idx,
                description=desc,
                marks_allocated=round(alloc * scale, 2),
                required_keywords=[str(k) for k in (rp.get("required_keywords") or []) if str(k).strip()],
                accepted_alternatives=[str(a) for a in (rp.get("accepted_alternatives") or []) if str(a).strip()],
                concept_key=str(rp.get("concept_key") or f"ai_pt_{idx}")[:80],
            )
        )

    db.commit()
    db.refresh(scheme)
    return scheme


def batch_generate_missing_answer_keys(
    db: Session,
    subject_id: int | None = None,
    limit: int = 25,
) -> dict:
    """Admin-triggered batch generation for MCQs lacking trusted answer keys."""
    q = (
        db.query(Question)
        .options(joinedload(Question.options))
        .filter(
            Question.question_type == "mcq",
            Question.status == "approved",
            Question.answer_key_source.notin_(["OFFICIAL", "ADMIN_VERIFIED", "AI_GENERATED"]),
        )
    )
    if subject_id:
        q = q.filter(Question.subject_id == subject_id)
    rows = q.limit(max(1, min(100, limit))).all()

    summary = {"processed": 0, "generated": 0, "pending_review": 0, "skipped_cached": 0, "errors": 0, "details": []}
    for question in rows:
        res = ensure_mcq_answer_key(db, question)
        summary["processed"] += 1
        st = res.get("status")
        if st == "generated":
            summary["generated"] += 1
        elif st in ("cached_trusted", "cached_ai", "cached_official_backfilled"):
            summary["skipped_cached"] += 1
        elif st in ("low_confidence", "verification_disagreement", "verification_failed", "cached_pending_review"):
            summary["pending_review"] += 1
        elif st == "configuration_required":
            summary["errors"] += 1
            summary["configuration_message"] = res.get("reason")
            break
        else:
            summary["errors"] += 1
        summary["details"].append({"question_id": question.id, "status": st, "source": res.get("source")})
    return summary
