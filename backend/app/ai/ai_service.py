"""Dedicated external AI API service module for CBSE Class 12 descriptive answer evaluation.

Security guarantees:
- Reads API credentials exclusively from environment variables via `app.config.settings`.
- Never hardcodes, logs, prints, or returns secret keys (not even partial prefixes).
- Never pretends an external AI evaluation occurred when the API key is missing or fails.
"""

import json

from app.ai.llm_provider import LLMCallResult, get_llm_provider
from app.config import settings
from app.models.question import MarkingScheme, Question

SUPPORTED_PROVIDERS = ("openai", "gemini", "anthropic")


def get_ai_configuration_status() -> dict:
    """Return safe, non-secret status metadata about the external AI API configuration."""
    provider = settings.LLM_PROVIDER.lower().strip()

    if provider in ("", "none"):
        return {
            "configured": False,
            "provider": "none",
            "model": "none",
            "required_env_var": "LLM_PROVIDER",
            "status": "configuration_required",
            "message": (
                "External AI API is not configured. To enable AI rubric evaluation, set "
                "LLM_PROVIDER (openai, gemini, or anthropic) and the corresponding API key "
                "in backend/.env, then restart the backend server."
            ),
        }

    if provider not in SUPPORTED_PROVIDERS:
        return {
            "configured": False,
            "provider": provider,
            "model": "none",
            "required_env_var": "LLM_PROVIDER",
            "status": "configuration_required",
            "message": (
                f"Unsupported LLM_PROVIDER '{provider}' in backend/.env. "
                "Use one of: openai, gemini, anthropic, or none."
            ),
        }

    key_env = settings.active_llm_key_env_name
    if not settings.has_configured_llm_key:
        return {
            "configured": False,
            "provider": provider,
            "model": settings.active_llm_model,
            "required_env_var": key_env,
            "status": "configuration_required",
            "message": (
                f"LLM_PROVIDER is set to '{provider}', but {key_env} is missing in backend/.env. "
                "Add a valid API key to backend/.env and restart the backend server to enable AI evaluation."
            ),
        }

    return {
        "configured": True,
        "provider": provider,
        "model": settings.active_llm_model,
        "required_env_var": key_env,
        "status": "ready",
        "message": f"External AI provider '{provider}' ({settings.active_llm_model}) is configured.",
    }


def build_cbse_evaluation_prompt(
    question: Question, scheme: MarkingScheme, student_answer: str
) -> str:
    """Construct a strict CBSE Class 12 marking-scheme rubric prompt."""
    rubric_points = [
        {
            "marking_point_id": p.id,
            "description": p.description,
            "max_marks": float(p.marks_allocated),
            "required_keywords": p.required_keywords or [],
            "accepted_alternatives": p.accepted_alternatives or [],
        }
        for p in scheme.points
    ]
    return (
        "Evaluate the following CBSE Class 12 student descriptive answer strictly against "
        "the official marking scheme rubric provided below.\n"
        "Rules:\n"
        "- Award marks ONLY for rubric points clearly demonstrated in the student's answer.\n"
        "- Accept scientifically equivalent phrasing when accurate.\n"
        "- Do NOT award full marks merely for loose topical similarity.\n"
        "- Never exceed max_marks for any point or for the total score.\n"
        "- Never double-count the same concept.\n"
        "- Clearly explain every deduction.\n\n"
        f"Question ({question.marks} marks): {question.question_text}\n"
        f"Official Expected Answer: {scheme.official_answer}\n"
        f"Common Incorrect Statements: {json.dumps(scheme.common_incorrect_statements or [])}\n"
        f"Partial Credit Allowed: {scheme.partial_credit_allowed}\n"
        f"Rubric Points: {json.dumps(rubric_points)}\n"
        f"Student Answer: {student_answer}\n\n"
        "Respond with valid JSON ONLY using this exact schema:\n"
        "{\n"
        '  "point_results": [\n'
        '    {"marking_point_id": int, "awarded_marks": float, "achieved": bool, "feedback": str, "matched_phrase": str|null}\n'
        "  ],\n"
        '  "correct_points_identified": [str],\n'
        '  "missing_points": [str],\n'
        '  "incorrect_concepts": [str],\n'
        '  "explanation": str,\n'
        '  "confidence": float\n'
        "}"
    )


def _normalize_ai_payload(
    question: Question, scheme: MarkingScheme, call_result: LLMCallResult
) -> dict:
    """Validate, clamp, and normalize an AI provider JSON response strictly against the rubric."""
    payload = call_result.data or {}
    raw_points = payload.get("point_results")
    if not isinstance(raw_points, list):
        return {
            "status": "invalid_response",
            "ok": False,
            "provider_used": call_result.provider,
            "model_used": call_result.model,
            "configuration_message": None,
            "error_message": "External AI response omitted the required 'point_results' list.",
        }

    max_marks = float(question.marks)
    point_map = {p.id: p for p in scheme.points}
    seen_concepts: set[str] = set()
    seen_point_ids: set[int] = set()
    sanitized_points: list[dict] = []
    correct_points: list[str] = []
    missing_points: list[str] = []
    total = 0.0

    for item in raw_points:
        if not isinstance(item, dict):
            continue
        pid = item.get("marking_point_id")
        p = point_map.get(pid)
        if not p or pid in seen_point_ids:
            continue
        seen_point_ids.add(pid)

        if p.concept_key and p.concept_key in seen_concepts:
            continue
        if p.concept_key:
            seen_concepts.add(p.concept_key)

        try:
            raw_award = float(item.get("awarded_marks", 0.0))
        except (TypeError, ValueError):
            raw_award = 0.0

        clamped = round(max(0.0, min(float(p.marks_allocated), raw_award)), 2)
        achieved = clamped >= float(p.marks_allocated) - 1e-6
        total += clamped

        if achieved:
            correct_points.append(p.description)
        else:
            missing_points.append(p.description)

        sanitized_points.append(
            {
                "marking_point_id": p.id,
                "point_description": p.description,
                "max_marks": float(p.marks_allocated),
                "awarded_marks": clamped,
                "achieved": achieved,
                "feedback": str(item.get("feedback", "")).strip(),
                "matched_phrase": item.get("matched_phrase"),
            }
        )

    # Any rubric points omitted by the model are explicitly recorded as missing (never silently dropped)
    for p in scheme.points:
        if p.id not in seen_point_ids:
            missing_points.append(p.description)
            sanitized_points.append(
                {
                    "marking_point_id": p.id,
                    "point_description": p.description,
                    "max_marks": float(p.marks_allocated),
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": "Not addressed in student response.",
                    "matched_phrase": None,
                }
            )

    total = round(max(0.0, min(max_marks, total)), 2)
    try:
        conf = float(payload.get("confidence", 0.8))
    except (TypeError, ValueError):
        conf = 0.5
    conf = round(max(0.0, min(1.0, conf)), 2)

    incorrect_raw = payload.get("incorrect_concepts")
    incorrect_concepts = (
        [str(x).strip() for x in incorrect_raw if str(x).strip()]
        if isinstance(incorrect_raw, list)
        else []
    )
    explanation = str(payload.get("explanation", "")).strip() or (
        f"Evaluated by {call_result.provider} against the official CBSE marking scheme: "
        f"{total:g}/{max_marks:g} marks awarded."
    )

    needs_review = conf < 0.65 or question.has_diagram_or_equation
    review_reason = (
        "Low external AI evaluation confidence — flagged for manual review."
        if conf < 0.65
        else (
            "Question involves a diagram/equation requiring visual verification."
            if question.has_diagram_or_equation
            else None
        )
    )

    return {
        "ok": True,
        "status": "ai_evaluated",
        "question_id": question.id,
        "marks_awarded": total,
        "awarded_marks": total,
        "max_marks": max_marks,
        "is_correct": total >= max_marks * 0.99,
        "evaluation_method": "hybrid_llm_rubric",
        "evaluation_source": "demo_rubric" if question.is_demo else "official_cbse_rubric",
        "provider_used": call_result.provider,
        "model_used": call_result.model,
        "confidence": conf,
        "needs_manual_review": needs_review,
        "review_reason": review_reason,
        "correct_points_identified": correct_points,
        "missing_points": missing_points,
        "incorrect_concepts": incorrect_concepts,
        "explanation": explanation,
        "suggested_answer": scheme.official_answer,
        "point_results": sanitized_points,
        "configuration_message": None,
        "error_message": None,
    }


def evaluate_without_official_rubric_with_ai(question: Question, student_answer: str) -> dict:
    """AI-assisted evaluation when NO official CBSE marking scheme PDF is attached yet.

    Strictly distinguishes AI-generated criteria from official CBSE marking schemes:
    - Sets `evaluation_source='ai_assisted_no_official_rubric'`
    - Caps confidence at 0.85 and flags anything < 0.75 for teacher/admin review
    - Never fabricates an official CBSE marking scheme reference
    """
    config_status = get_ai_configuration_status()
    if not config_status["configured"]:
        return {
            "ok": False,
            "status": "configuration_required",
            "provider_used": config_status["provider"],
            "model_used": config_status["model"],
            "configuration_message": config_status["message"],
            "error_message": None,
        }

    provider = get_llm_provider()
    if provider is None:
        return {
            "ok": False,
            "status": "configuration_required",
            "provider_used": settings.LLM_PROVIDER.lower().strip() or "none",
            "model_used": settings.active_llm_model,
            "configuration_message": config_status["message"],
            "error_message": None,
        }

    max_marks = float(question.marks)
    prompt = (
        "You are a strict CBSE Class 12 board examiner. NO official CBSE marking scheme PDF "
        "is attached to this question, so provide a scientifically accurate AI-assisted evaluation.\n"
        "Rules:\n"
        "- Solve the question rigorously first to determine the validated expected answer.\n"
        "- Award marks strictly for scientifically correct steps/concepts in the student's answer.\n"
        "- NEVER award marks just because an answer looks numerically similar or vaguely related.\n"
        "- Check units, signs, formulas, and stoichiometry strictly.\n"
        "- Never exceed max_marks.\n"
        "- Clearly distinguish this as AI-assisted criteria (NOT an official CBSE marking scheme).\n\n"
        f"Question ({question.marks} marks, type={question.question_type}): {question.question_text}\n"
        f"Student Answer: {student_answer}\n\n"
        "Respond with valid JSON ONLY using this exact schema:\n"
        "{\n"
        '  "expected_answer": str,\n'
        '  "awarded_marks": float,\n'
        '  "point_results": [\n'
        '    {"description": str, "max_marks": float, "awarded_marks": float, "achieved": bool, "feedback": str}\n'
        "  ],\n"
        '  "correct_points_identified": [str],\n'
        '  "missing_points": [str],\n'
        '  "incorrect_concepts": [str],\n'
        '  "explanation": str,\n'
        '  "confidence": float\n'
        "}"
    )

    call_result = provider.evaluate_rubric_result(prompt)
    if not call_result.ok:
        return {
            "ok": False,
            "status": call_result.status,
            "provider_used": call_result.provider,
            "model_used": call_result.model,
            "configuration_message": None,
            "error_message": call_result.error_message,
        }

    data = call_result.data or {}
    raw_points = data.get("point_results")
    if not isinstance(raw_points, list) or not str(data.get("expected_answer", "")).strip():
        return {
            "ok": False,
            "status": "invalid_response",
            "provider_used": call_result.provider,
            "model_used": call_result.model,
            "configuration_message": None,
            "error_message": "External AI response omitted expected_answer or point_results.",
        }

    sanitized_points = []
    correct_pts = []
    missing_pts = []
    running_total = 0.0
    for item in raw_points:
        if not isinstance(item, dict):
            continue
        try:
            p_max = max(0.0, float(item.get("max_marks", 0.0)))
            p_awd = max(0.0, min(p_max, float(item.get("awarded_marks", 0.0))))
        except (TypeError, ValueError):
            continue
        running_total += p_awd
        desc = str(item.get("description", "AI-assisted criterion")).strip()
        achieved = p_awd >= p_max - 1e-6 and p_max > 0
        if achieved:
            correct_pts.append(desc)
        else:
            missing_pts.append(desc)
        sanitized_points.append(
            {
                "marking_point_id": None,
                "point_description": f"[AI-assisted] {desc}",
                "max_marks": round(p_max, 2),
                "awarded_marks": round(p_awd, 2),
                "achieved": achieved,
                "feedback": str(item.get("feedback", "")).strip(),
                "matched_phrase": None,
            }
        )

    final_marks = round(max(0.0, min(max_marks, running_total if sanitized_points else float(data.get("awarded_marks", 0.0)))), 2)
    try:
        conf = float(data.get("confidence", 0.7))
    except (TypeError, ValueError):
        conf = 0.6
    # Cap confidence when evaluating without an official CBSE marking scheme
    conf = round(max(0.0, min(0.85, conf)), 2)

    needs_review = conf < 0.75 or question.has_diagram_or_equation
    review_reason = (
        "AI-assisted evaluation without official CBSE marking scheme — teacher/admin verification recommended."
        if needs_review
        else None
    )

    return {
        "ok": True,
        "status": "ai_evaluated",
        "question_id": question.id,
        "marks_awarded": final_marks,
        "awarded_marks": final_marks,
        "max_marks": max_marks,
        "is_correct": final_marks >= max_marks * 0.99,
        "evaluation_method": "ai_assisted_no_official_rubric",
        "evaluation_source": "ai_assisted_no_official_rubric",
        "provider_used": call_result.provider,
        "model_used": call_result.model,
        "confidence": conf,
        "needs_manual_review": needs_review,
        "review_reason": review_reason,
        "correct_points_identified": correct_pts,
        "missing_points": missing_pts,
        "incorrect_concepts": [str(x).strip() for x in (data.get("incorrect_concepts") or []) if str(x).strip()],
        "explanation": (
            "[AI-assisted criteria — no official CBSE marking scheme attached] "
            + str(data.get("explanation", "")).strip()
        ),
        "suggested_answer": str(data.get("expected_answer", "")).strip(),
        "point_results": sanitized_points,
        "configuration_message": None,
        "error_message": None,
    }


def verify_ai_connectivity() -> dict:
    """Safely test live connectivity to the configured external AI API (never exposes secrets)."""
    status_info = get_ai_configuration_status()
    if not status_info["configured"]:
        return {
            "ok": False,
            **status_info,
        }
    provider = get_llm_provider()
    if provider is None:
        return {"ok": False, **status_info}

    ping = provider.evaluate_rubric_result(
        'Respond strictly with valid JSON: {"ping": "ok", "ready": true}'
    )
    if not ping.ok:
        return {
            "ok": False,
            "configured": True,
            "provider": provider.name,
            "model": provider.model,
            "status": ping.status,
            "message": ping.error_message,
        }
    return {
        "ok": True,
        "configured": True,
        "provider": provider.name,
        "model": provider.model,
        "status": "connected",
        "message": f"Successfully verified live connectivity with {provider.name} ({provider.model}).",
    }


def evaluate_descriptive_with_ai(
    question: Question, scheme: MarkingScheme, student_answer: str
) -> dict:
    """Call the configured external AI API to evaluate a descriptive answer against CBSE rubrics.

    Returns a structured dictionary describing either the validated AI evaluation OR a clear
    configuration/error status (`configuration_required`, `invalid_api_key`, `rate_limited`,
    `timeout`, `network_error`, `api_error`, `invalid_response`). Never fabricates AI output.
    """
    config_status = get_ai_configuration_status()
    if not config_status["configured"]:
        return {
            "ok": False,
            "status": "configuration_required",
            "provider_used": config_status["provider"],
            "model_used": config_status["model"],
            "configuration_message": config_status["message"],
            "error_message": None,
        }

    provider = get_llm_provider()
    if provider is None:
        return {
            "ok": False,
            "status": "configuration_required",
            "provider_used": settings.LLM_PROVIDER.lower().strip() or "none",
            "model_used": settings.active_llm_model,
            "configuration_message": config_status["message"],
            "error_message": None,
        }

    prompt = build_cbse_evaluation_prompt(question, scheme, student_answer)
    call_result = provider.evaluate_rubric_result(prompt)
    if not call_result.ok:
        return {
            "ok": False,
            "status": call_result.status,
            "provider_used": call_result.provider,
            "model_used": call_result.model,
            "configuration_message": None,
            "error_message": call_result.error_message,
        }

    return _normalize_ai_payload(question, scheme, call_result)
