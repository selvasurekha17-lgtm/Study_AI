"""Strict marking-scheme-based AI & deterministic answer evaluation engine.

Core guarantees:
- Never awards full marks merely for loose topical similarity.
- Evaluates strictly against each stored MarkingPoint.
- Recognises accepted alternative expressions & required scientific terminology.
- Prevents double-counting concepts via concept_key.
- Penalises known incorrect statements per rubric.
- Never exceeds max_marks or drops below 0.
- Flags low-confidence responses for manual review rather than guessing.
"""

import re

from app.ai.ai_service import (
    evaluate_descriptive_with_ai,
    evaluate_without_official_rubric_with_ai,
)
from app.ai.numerical_evaluator import detect_numerical_spec, evaluate_numerical_answer
from app.ai.similarity import compute_text_similarities, normalize_text
from app.models.question import MarkingPoint, Question

NEGATION_WORDS = {"not", "never", "no", "cannot", "doesn't", "doesnt", "isn't", "isnt", "without"}


def _split_clauses(text: str) -> list[str]:
    parts = re.split(r"[.!?\n;]+", text)
    return [p.strip() for p in parts if p.strip()]


def _check_term_match(text_norm: str, term: str, exact_order_only: bool = False) -> tuple[bool, str | None]:
    term_norm = normalize_text(term)
    if not term_norm:
        return False, None
    # Word-boundary aware match for short scientific terms to avoid false substring hits
    pattern = r"(?<![a-z0-9])" + re.escape(term_norm) + r"(?![a-z0-9])"
    if re.search(pattern, text_norm):
        return True, term
    if exact_order_only:
        return False, None
    # Multi-word phrase relaxed check: all key tokens appear within same text
    tokens = [t for t in term_norm.split() if len(t) > 2]
    if len(tokens) >= 2 and all(
        re.search(r"(?<![a-z0-9])" + re.escape(tok) + r"(?![a-z0-9])", text_norm) for tok in tokens
    ):
        return True, term
    return False, None


def _detect_contradiction(student_norm: str, description: str, keywords: list[str]) -> str | None:
    """Simple check for explicit negation right before a core rubric term."""
    for kw in keywords:
        kw_norm = normalize_text(kw)
        if not kw_norm or len(kw_norm) < 4:
            continue
        pat = r"\b(?:not|never|no|doesn't|does not|cannot)\b(?:\s+\w+){0,2}\s+" + re.escape(kw_norm)
        if re.search(pat, student_norm):
            # Only flag if the official description doesn't itself contain that negation
            if not re.search(pat, normalize_text(description)):
                return f"Possible contradiction near '{kw}'."
    return None


def evaluate_mcq(
    question: Question,
    selected_option_label: str | None,
    selected_option_id: int | None = None,
    selected_option_text: str | None = None,
) -> dict:
    """Deterministic MCQ evaluation matching canonical option ID, label, or normalized text.

    Never depends on external LLMs, never compares against question.id, and never
    marks a question as 'wrong' when no official answer key exists in the database.
    """
    correct_opt = next((o for o in question.options if o.is_correct), None)
    max_marks = float(question.marks)

    norm_label = (selected_option_label or "").strip().upper()
    norm_text = re.sub(r"\s+", " ", (selected_option_text or "").strip().lower())

    # Resolve which option object the student selected (NEVER compare against question.id!)
    selected_opt = None
    if selected_option_id is not None:
        selected_opt = next((o for o in question.options if o.id == selected_option_id), None)
    if selected_opt is None and norm_label:
        selected_opt = next(
            (o for o in question.options if (o.option_label or "").strip().upper() == norm_label),
            None,
        )
    if selected_opt is None and norm_text:
        selected_opt = next(
            (
                o
                for o in question.options
                if re.sub(r"\s+", " ", (o.option_text or "").strip().lower()) == norm_text
            ),
            None,
        )

    is_unanswered = selected_opt is None and not norm_label and not norm_text

    # Honest handling for imported real CBSE MCQs whose official answer key PDF isn't attached yet
    if correct_opt is None:
        selected_desc = (
            f"{selected_opt.option_label}) {selected_opt.option_text}"
            if selected_opt
            else (norm_label or "None")
        )
        return {
            "question_id": question.id,
            "max_marks": max_marks,
            "marks_awarded": 0.0,
            "awarded_marks": 0.0,
            "is_correct": False,
            "is_unanswered": is_unanswered,
            "evaluation_method": "exact_mcq",
            "provider_used": "deterministic",
            "ai_status": "no_answer_key",
            "confidence": 0.0,
            "needs_manual_review": True,
            "review_reason": "Official MCQ answer key / marking scheme PDF has not been imported for this question yet.",
            "correct_points_identified": [],
            "missing_points": [],
            "incorrect_concepts": [],
            "explanation": (
                f"Your selection ({selected_desc}) was recorded safely. "
                "This question is pending review (NOT marked wrong) because its official CBSE answer key has not been attached yet."
            ),
            "suggested_answer": "Awaiting official CBSE answer key.",
            "point_results": [],
        }

    correct_label = (correct_opt.option_label or "").strip().upper()
    correct_text = correct_opt.option_text or ""

    if is_unanswered:
        return {
            "question_id": question.id,
            "max_marks": max_marks,
            "marks_awarded": 0.0,
            "awarded_marks": 0.0,
            "is_correct": False,
            "is_unanswered": True,
            "evaluation_method": "exact_mcq",
            "provider_used": "deterministic",
            "ai_status": "deterministic_mcq",
            "confidence": 1.0,
            "needs_manual_review": False,
            "review_reason": None,
            "correct_points_identified": [],
            "missing_points": [f"Correct option {correct_label}"],
            "incorrect_concepts": ["Question left unanswered."],
            "explanation": f"No option selected. Correct answer is {correct_label}: {correct_text}.",
            "suggested_answer": f"{correct_label}) {correct_text}",
            "point_results": [
                {
                    "marking_point_id": None,
                    "point_description": f"Select correct option ({correct_label})",
                    "max_marks": max_marks,
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": f"Unanswered. Expected option {correct_label}.",
                    "matched_phrase": None,
                }
            ],
        }

    # Prefer canonical option ID match when both option objects exist
    if selected_opt is not None:
        is_correct = selected_opt.id == correct_opt.id
        display_sel = selected_opt.option_label
    else:
        is_correct = norm_label == correct_label
        display_sel = norm_label

    key_source = (getattr(question, "answer_key_source", None) or "OFFICIAL").upper()
    key_conf = getattr(question, "answer_key_confidence", None)
    key_reason = (getattr(question, "answer_key_reasoning", None) or "").strip()
    key_model = getattr(question, "answer_key_model", None) or "deterministic"

    explanation = ""
    if key_source == "AI_GENERATED" and key_reason:
        explanation = f"[AI-generated answer key — NOT an official CBSE key] {key_reason}"
    elif question.marking_scheme and question.marking_scheme.explanation:
        explanation = question.marking_scheme.explanation
    else:
        explanation = f"The correct option is {correct_label}: {correct_text}."

    eval_method = "ai_generated_mcq" if key_source == "AI_GENERATED" else "exact_mcq"
    provider_label = key_model if key_source == "AI_GENERATED" else "deterministic"
    conf_val = float(key_conf) if key_conf is not None else (0.9 if key_source == "AI_GENERATED" else 1.0)
    needs_rev = key_source == "AI_GENERATED" and conf_val < 0.85

    return {
        "question_id": question.id,
        "max_marks": max_marks,
        "marks_awarded": max_marks if is_correct else 0.0,
        "awarded_marks": max_marks if is_correct else 0.0,
        "is_correct": is_correct,
        "is_unanswered": False,
        "evaluation_method": eval_method,
        "provider_used": provider_label,
        "answer_key_source": key_source,
        "ai_status": "ai_key_mcq" if key_source == "AI_GENERATED" else "deterministic_mcq",
        "confidence": conf_val,
        "needs_manual_review": needs_rev,
        "review_reason": (
            f"Graded using AI-generated answer key (confidence {round(conf_val * 100)}%) — admin verification optional."
            if needs_rev
            else None
        ),
        "correct_points_identified": [f"Correct option {correct_label}"] if is_correct else [],
        "missing_points": [] if is_correct else [f"Correct option {correct_label}"],
        "incorrect_concepts": [] if is_correct else [f"Selected option {display_sel} instead of {correct_label}."],
        "explanation": explanation,
        "suggested_answer": f"{correct_label}) {correct_text}",
        "point_results": [
            {
                "marking_point_id": None,
                "point_description": (
                    f"Select correct option ({correct_label}) [AI-generated key]"
                    if key_source == "AI_GENERATED"
                    else f"Select correct option ({correct_label})"
                ),
                "max_marks": max_marks,
                "awarded_marks": max_marks if is_correct else 0.0,
                "achieved": is_correct,
                "feedback": "Correct!" if is_correct else f"Incorrect. Expected option {correct_label}.",
                "matched_phrase": display_sel if is_correct else None,
            }
        ],
    }


def _evaluate_point_deterministic(
    student_text: str,
    student_norm: str,
    clauses: list[str],
    point: MarkingPoint,
    partial_credit_allowed: bool,
    wrong_statements: list[str] | None = None,
) -> dict:
    keywords = [k for k in (point.required_keywords or []) if str(k).strip()]
    alternatives = [a for a in (point.accepted_alternatives or []) if str(a).strip()]
    all_targets = [point.description] + alternatives

    # Split into fine-grained sub-clauses (also split on "and" / "whereas" / "while" / "but")
    subclauses = [
        normalize_text(sc)
        for c in (clauses if clauses else [student_text])
        for sc in re.split(r"\b(?:and|whereas|while|but)\b|,", c, flags=re.IGNORECASE)
        if sc.strip()
    ]
    if not subclauses:
        subclauses = [student_norm]

    matched_phrase: str | None = None
    hit_keywords: list[str] = []
    missing_keywords: list[str] = []

    # Check if ALL keywords co-occur inside the same sub-clause (prevents swapped-pair false positives!)
    cooccurring_clause = None
    if keywords:
        for sc in subclauses:
            if all(_check_term_match(sc, kw, exact_order_only=True)[0] for kw in keywords):
                cooccurring_clause = sc
                break

    for kw in keywords:
        ok, term = _check_term_match(student_norm, kw, exact_order_only=True)
        if ok:
            hit_keywords.append(term or kw)
        else:
            missing_keywords.append(kw)

    # Check explicit accepted alternative phrase match (ordered to preserve scientific directionality)
    alt_matched = False
    for alt in alternatives:
        ok, term = _check_term_match(student_norm, alt, exact_order_only=True)
        if ok:
            alt_matched = True
            matched_phrase = term
            break

    # Compute best clause similarity against description + accepted alternatives
    candidates = clauses if clauses else [student_text]
    best_sim = 0.0
    for target in all_targets:
        sims = compute_text_similarities(target, candidates)
        if sims:
            best_sim = max(best_sim, max(sims))

    contradiction = _detect_contradiction(student_norm, point.description, keywords)
    # Also detect if a known common incorrect statement directly contradicts this point's keywords
    if not contradiction and wrong_statements and keywords:
        for ws in wrong_statements:
            ws_norm = normalize_text(ws)
            if _check_term_match(student_norm, ws, exact_order_only=True)[0]:
                # If the wrong statement shares a primary keyword with this point, invalidate the point
                if any(_check_term_match(ws_norm, kw, exact_order_only=True)[0] for kw in keywords):
                    contradiction = f"Contradicted by incorrect statement: '{ws}'."
                    break

    kw_ratio = (len(hit_keywords) / len(keywords)) if keywords else best_sim

    awarded = 0.0
    achieved = False
    feedback = ""
    confidence = 0.85

    if contradiction:
        awarded = 0.0
        achieved = False
        feedback = f"Not awarded: {contradiction}"
        confidence = 0.90
    elif alt_matched and (not keywords or cooccurring_clause is not None):
        awarded = float(point.marks_allocated)
        achieved = True
        feedback = f"Achieved via accepted alternative phrasing ('{matched_phrase}')."
        confidence = 0.9
    elif keywords and cooccurring_clause is not None:
        # All required scientific keywords appear together in the same clause
        awarded = float(point.marks_allocated)
        achieved = True
        matched_phrase = ", ".join(hit_keywords)
        feedback = f"Achieved: includes required terms ({matched_phrase})."
        confidence = 0.88 if best_sim >= 0.25 else 0.72
    elif keywords and kw_ratio >= 0.5:
        if partial_credit_allowed and point.marks_allocated >= 1.0:
            awarded = round(float(point.marks_allocated) * 0.5, 2)
            achieved = False
            matched_phrase = ", ".join(hit_keywords)
            feedback = (
                f"Partial credit ({awarded}/{point.marks_allocated}): mentioned {matched_phrase}, "
                f"but missing required detail ({', '.join(missing_keywords)})."
            )
            confidence = 0.68
        else:
            awarded = 0.0
            achieved = False
            feedback = (
                f"Not awarded: missing required key pairing ({', '.join(missing_keywords or keywords)})."
            )
            confidence = 0.76
    elif not keywords and best_sim >= 0.62:
        awarded = float(point.marks_allocated)
        achieved = True
        feedback = "Achieved: response matches this rubric point."
        confidence = 0.72
    elif not keywords and best_sim >= 0.40 and partial_credit_allowed:
        awarded = round(float(point.marks_allocated) * 0.5, 2)
        achieved = False
        feedback = "Partial credit: concept partially addressed; include full scientific detail."
        confidence = 0.55
    else:
        awarded = 0.0
        achieved = False
        if missing_keywords:
            feedback = f"Missing scoring point. Expected terms: {', '.join(missing_keywords)}."
        else:
            feedback = f"Missing scoring point: {point.description}"
        confidence = 0.80 if kw_ratio < 0.25 else 0.58

    return {
        "marking_point_id": point.id,
        "point_description": point.description,
        "max_marks": float(point.marks_allocated),
        "awarded_marks": max(0.0, min(float(point.marks_allocated), awarded)),
        "achieved": achieved,
        "feedback": feedback,
        "matched_phrase": matched_phrase,
        "confidence": confidence,
        "concept_key": point.concept_key,
        "contradiction": contradiction,
    }


def evaluate_descriptive(question: Question, student_text: str | None) -> dict:
    """Evaluate a descriptive/short/numerical/case-based answer strictly against its rubric.

    When an external AI API provider & key are configured in `backend/.env`, calls
    `evaluate_descriptive_with_ai()`. If the API key is missing or the API fails, NEVER
    pretends an external AI evaluation was performed — explicitly reports the
    configuration/error notice and falls back transparently to deterministic rubric scoring.
    """
    max_marks = float(question.marks)
    cleaned = (student_text or "").strip()
    scheme = question.marking_scheme

    if not cleaned:
        missing_all = [p.description for p in (scheme.points if scheme else [])]
        return {
            "question_id": question.id,
            "max_marks": max_marks,
            "marks_awarded": 0.0,
            "awarded_marks": 0.0,
            "is_correct": False,
            "evaluation_method": "deterministic_rubric",
            "provider_used": "deterministic",
            "ai_status": "skipped_empty",
            "confidence": 1.0,
            "needs_manual_review": False,
            "review_reason": None,
            "correct_points_identified": [],
            "missing_points": missing_all,
            "incorrect_concepts": ["No answer submitted."],
            "explanation": "Zero marks awarded because no answer was provided.",
            "suggested_answer": scheme.official_answer if scheme else "",
            "point_results": [
                {
                    "marking_point_id": p.id,
                    "point_description": p.description,
                    "max_marks": float(p.marks_allocated),
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": "Not attempted.",
                    "matched_phrase": None,
                }
                for p in (scheme.points if scheme else [])
            ],
        }

    # 1. Check dedicated scientific numerical evaluator first (handles units, tolerances, step credit!)
    num_spec = detect_numerical_spec(question.question_text, max_marks)
    if num_spec is not None:
        return evaluate_numerical_answer(
            question_id=question.id,
            spec=num_spec,
            student_answer=cleaned,
            partial_credit_allowed=scheme.partial_credit_allowed if scheme else True,
        )

    # 2. If NO official marking scheme exists, try AI-assisted evaluation (clearly labeled!),
    #    never inventing official CBSE marking points.
    if not scheme or not scheme.points:
        ai_assist = evaluate_without_official_rubric_with_ai(question, cleaned)
        if ai_assist.get("ok"):
            return ai_assist
        reason_detail = ai_assist.get("configuration_message") or ai_assist.get("error_message") or ""
        status_lbl = ai_assist.get("status", "configuration_required")
        return {
            "question_id": question.id,
            "max_marks": max_marks,
            "marks_awarded": 0.0,
            "awarded_marks": 0.0,
            "is_correct": False,
            "evaluation_method": "pending_manual_review",
            "evaluation_source": "no_official_rubric",
            "provider_used": "unconfigured" if status_lbl == "configuration_required" else "deterministic_fallback",
            "ai_status": status_lbl,
            "confidence": 0.0,
            "needs_manual_review": True,
            "review_reason": (
                "No official CBSE marking scheme rubric is attached to this question yet. "
                + (f"External AI-assisted grading unavailable ({status_lbl}): {reason_detail}" if reason_detail else "")
            ).strip(),
            "correct_points_identified": [],
            "missing_points": [],
            "incorrect_concepts": [],
            "explanation": (
                "This question does not have an official CBSE marking scheme attached, and external AI evaluation "
                "was not executed. Flagged for teacher/admin review — no arbitrary marks were assigned."
            ),
            "suggested_answer": scheme.official_answer if scheme else "Awaiting official CBSE marking scheme.",
            "point_results": [],
        }

    # Attempt external AI rubric evaluation via dedicated ai_service module
    ai_notice: str | None = None
    ai_status = "deterministic_rubric"
    ai_result = evaluate_descriptive_with_ai(question, scheme, cleaned)
    if ai_result.get("ok"):
        ai_result["ai_status"] = "ai_evaluated"
        return ai_result

    ai_status = ai_result.get("status", "configuration_required")
    ai_notice = ai_result.get("configuration_message") or ai_result.get("error_message")

    # Deterministic strict rubric evaluation (clearly disclosed when external AI was not used)
    student_norm = normalize_text(cleaned)
    clauses = _split_clauses(cleaned)
    seen_concepts: set[str] = set()
    point_results = []
    confidences = []
    incorrect_concepts: list[str] = []
    total_awarded = 0.0

    for point in scheme.points:
        res = _evaluate_point_deterministic(
            cleaned,
            student_norm,
            clauses,
            point,
            scheme.partial_credit_allowed,
            wrong_statements=scheme.common_incorrect_statements or [],
        )
        # Prevent double-counting the same concept
        if point.concept_key and point.concept_key in seen_concepts:
            res["awarded_marks"] = 0.0
            res["achieved"] = False
            res["feedback"] = "Not double-counted: concept already scored in another rubric point."
        elif point.concept_key and res["awarded_marks"] > 0:
            seen_concepts.add(point.concept_key)

        if res["contradiction"]:
            incorrect_concepts.append(res["contradiction"])

        total_awarded += res["awarded_marks"]
        confidences.append(res["confidence"])
        point_results.append(
            {
                "marking_point_id": res["marking_point_id"],
                "point_description": res["point_description"],
                "max_marks": res["max_marks"],
                "awarded_marks": res["awarded_marks"],
                "achieved": res["achieved"],
                "feedback": res["feedback"],
                "matched_phrase": res["matched_phrase"],
            }
        )

    # Check common incorrect statements listed in official marking scheme (ordered match!)
    penalty = 0.0
    for wrong_stmt in (scheme.common_incorrect_statements or []):
        ok, term = _check_term_match(student_norm, wrong_stmt, exact_order_only=True)
        if ok:
            incorrect_concepts.append(f"Incorrect concept detected: '{term}'.")
            penalty += 0.5

    final_marks = round(max(0.0, min(max_marks, total_awarded - penalty)), 2)
    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else 0.5

    correct_points_identified = [r["point_description"] for r in point_results if r["achieved"]]
    missing_points = [r["point_description"] for r in point_results if not r["achieved"]]

    needs_review = False
    review_reasons = []
    if avg_conf < 0.65:
        needs_review = True
        review_reasons.append("Deterministic rubric confidence below threshold (0.65).")
    if question.has_diagram_or_equation and final_marks < max_marks:
        needs_review = True
        review_reasons.append("Answer involves equation/diagram; manual verification recommended.")
    if penalty > 0:
        review_reasons.append(f"Deducted {penalty} mark(s) for known misconception.")
    if ai_notice:
        review_reasons.append(f"External AI not used ({ai_status}): {ai_notice}")

    achieved_cnt = len(correct_points_identified)

    explanation_parts = [
        f"Awarded {final_marks:g}/{max_marks:g} marks across {len(point_results)} rubric point(s) ({achieved_cnt} fully achieved)."
    ]
    if missing_points:
        explanation_parts.append("Missing or incomplete points: " + "; ".join(missing_points[:3]) + ".")
    if penalty > 0:
        explanation_parts.append(f"Misconception penalty applied: -{penalty:g} mark(s).")
    if scheme.explanation:
        explanation_parts.append(scheme.explanation)
    if ai_notice:
        explanation_parts.append(f"[Note: Scored with deterministic rubric — {ai_notice}]")

    return {
        "question_id": question.id,
        "max_marks": max_marks,
        "marks_awarded": final_marks,
        "awarded_marks": final_marks,
        "is_correct": final_marks >= max_marks * 0.99,
        "evaluation_method": "deterministic_rubric",
        "provider_used": "deterministic_rubric",
        "ai_status": ai_status,
        "confidence": avg_conf,
        "needs_manual_review": needs_review,
        "review_reason": " ".join(review_reasons) if review_reasons else None,
        "correct_points_identified": correct_points_identified,
        "missing_points": missing_points,
        "incorrect_concepts": incorrect_concepts,
        "explanation": " ".join(explanation_parts),
        "suggested_answer": scheme.official_answer,
        "configuration_message": ai_result.get("configuration_message"),
        "point_results": point_results,
    }


def evaluate_answer(
    question: Question,
    selected_option_label: str | None,
    text_answer: str | None,
    selected_option_id: int | None = None,
    selected_option_text: str | None = None,
) -> dict:
    if question.question_type == "mcq":
        return evaluate_mcq(
            question,
            selected_option_label,
            selected_option_id=selected_option_id,
            selected_option_text=selected_option_text,
        )
    return evaluate_descriptive(question, text_answer)
