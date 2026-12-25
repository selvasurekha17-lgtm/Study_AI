"""Strict scientific numerical answer evaluation engine.

Supports:
- Exact value & unit extraction from student answers (including scientific notation).
- Unit equivalence conversion (K <-> °C, g <-> kg, mL <-> L, cm <-> m, J <-> kJ, V <-> mV, etc.).
- Reasonable numerical rounding tolerances (rejects wrong answers even if vaguely similar,
  e.g., 273.15 K vs expected 270.67 K for freezing point depression!).
- Partial credit for verified formulas, substitutions, and intermediate calculations when rubric allows.
- Explicit deduction & explanation for calculation errors and missing units.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field


@dataclass
class Quantity:
    value: float
    unit: str  # canonical lowercase unit string or ""


# Conversion factors into a canonical base unit per dimension
_UNIT_CONVERSIONS: dict[str, tuple[str, float, float]] = {
    # (dimension, scale_to_base, offset_to_base)  -> base = value * scale + offset
    "k": ("temperature", 1.0, 0.0),
    "kelvin": ("temperature", 1.0, 0.0),
    "°c": ("temperature", 1.0, 273.15),
    "c": ("temperature", 1.0, 273.15),
    "celsius": ("temperature", 1.0, 273.15),
    "degc": ("temperature", 1.0, 273.15),
    "g": ("mass", 1.0, 0.0),
    "kg": ("mass", 1000.0, 0.0),
    "mg": ("mass", 0.001, 0.0),
    "m": ("length", 1.0, 0.0),
    "cm": ("length", 0.01, 0.0),
    "mm": ("length", 0.001, 0.0),
    "km": ("length", 1000.0, 0.0),
    "nm": ("length", 1e-9, 0.0),
    "l": ("volume", 1.0, 0.0),
    "ml": ("volume", 0.001, 0.0),
    "j": ("energy", 1.0, 0.0),
    "kj": ("energy", 1000.0, 0.0),
    "ev": ("energy", 1.602176634e-19, 0.0),
    "v": ("voltage", 1.0, 0.0),
    "mv": ("voltage", 0.001, 0.0),
    "a": ("current", 1.0, 0.0),
    "ma": ("current", 0.001, 0.0),
    "ω": ("resistance", 1.0, 0.0),
    "ohm": ("resistance", 1.0, 0.0),
    "ohms": ("resistance", 1.0, 0.0),
    "kω": ("resistance", 1000.0, 0.0),
    "mol/kg": ("molality", 1.0, 0.0),
    "mol kg-1": ("molality", 1.0, 0.0),
    "mol kg^-1": ("molality", 1.0, 0.0),
    "mol/l": ("molarity", 1.0, 0.0),
    "mol l-1": ("molarity", 1.0, 0.0),
    "molar": ("molarity", 1.0, 0.0),
    "s": ("time", 1.0, 0.0),
    "sec": ("time", 1.0, 0.0),
    "min": ("time", 60.0, 0.0),
    "hr": ("time", 3600.0, 0.0),
    "h": ("time", 3600.0, 0.0),
}

# Match numbers including negative, decimals, scientific notation, and optional unit
_NUM_UNIT_RE = re.compile(
    r"([+\-−]?\d+(?:\.\d+)?(?:\s*[×x*]\s*10\s*\^?\s*[+\-−]?\d+|[eE][+\-]?\d+)?)"
    r"\s*(°\s*C|deg\s*C|kelvin|celsius|mol\s*kg\s*[–−-]1|mol/kg|mol\s*L\s*[–−-]1|mol/L|"
    r"kJ|eV|kΩ|mV|mA|mL|mg|kg|km|cm|mm|nm|ohms?|hr|min|sec|K|C|g|m|L|J|V|A|Ω|s|M|h)?(?![A-Za-z])",
    re.IGNORECASE,
)


def _normalize_num_str(raw: str) -> float | None:
    s = raw.strip().replace("−", "-").replace("–", "-")
    # Handle "1.6 × 10^-19"
    sci = re.match(r"^([+\-]?\d+(?:\.\d+)?)\s*[×x*]\s*10\s*\^?\s*([+\-]?\d+)$", s)
    if sci:
        try:
            return float(sci.group(1)) * (10.0 ** int(sci.group(2)))
        except (ValueError, OverflowError):
            return None
    try:
        return float(s)
    except ValueError:
        return None


def _normalize_unit_str(unit: str) -> str:
    u = (unit or "").strip().lower().replace("–", "-").replace("−", "-").replace(" ", "")
    if u in ("°c", "degc"):
        return "°c"
    if u in ("molkg-1", "molkg^-1"):
        return "mol/kg"
    if u in ("moll-1", "moll^-1", "m"):
        return "mol/l"
    if u == "ohm" or u == "ohms":
        return "ω"
    if u == "kω":
        return "kω"
    return u


def extract_quantities(text: str) -> list[Quantity]:
    """Extract all numeric values with optional units from a text string."""
    # Pre-normalize middle dot decimals like 1·86
    s = re.sub(r"(\d)\s*[·•]\s*(\d)", r"\1.\2", text or "")
    results: list[Quantity] = []
    for m in _NUM_UNIT_RE.finditer(s):
        val = _normalize_num_str(m.group(1))
        if val is None or math.isnan(val) or math.isinf(val):
            continue
        unit = _normalize_unit_str(m.group(2) or "")
        results.append(Quantity(value=val, unit=unit))
    return results


def convert_to_base(qty: Quantity) -> tuple[str | None, float | None]:
    """Convert a Quantity to its canonical base dimension & value."""
    info = _UNIT_CONVERSIONS.get(qty.unit)
    if not info:
        return None, None
    dim, scale, offset = info
    return dim, qty.value * scale + offset


def values_match(
    student_qty: Quantity,
    expected_value: float,
    expected_unit: str,
    rel_tol: float = 0.005,
    abs_tol: float = 0.05,
) -> dict:
    """Compare a student Quantity strictly against an expected value + unit.

    Returns:
        {
          "value_match": bool,
          "unit_match": bool,
          "unit_missing": bool,
          "unit_wrong": bool,
          "converted_student_value": float | None,
          "reason": str,
        }
    """
    exp_u = _normalize_unit_str(expected_unit)
    exp_dim_val = convert_to_base(Quantity(expected_value, exp_u)) if exp_u else (None, None)
    exp_dim, exp_base = exp_dim_val

    # Temperature special case: unitless number vs K must NOT auto-pass °C ambiguity blindly
    stu_u = student_qty.unit
    if not stu_u:
        # Check raw magnitude ONLY to report missing unit accurately
        diff = abs(student_qty.value - expected_value)
        mag_ok = diff <= max(abs_tol, abs(expected_value) * rel_tol)
        return {
            "value_match": mag_ok,
            "unit_match": False,
            "unit_missing": bool(exp_u),
            "unit_wrong": False,
            "converted_student_value": student_qty.value,
            "reason": (
                f"Magnitude matches expected {expected_value:g}, but unit '{expected_unit}' is missing."
                if (mag_ok and exp_u)
                else f"Value {student_qty.value:g} does not match expected {expected_value:g} {expected_unit}."
            ),
        }

    # Both have units -> check dimensional compatibility & convert!
    stu_dim, stu_base = convert_to_base(student_qty)
    if exp_dim and stu_dim:
        if stu_dim != exp_dim:
            return {
                "value_match": False,
                "unit_match": False,
                "unit_missing": False,
                "unit_wrong": True,
                "converted_student_value": None,
                "reason": f"Incompatible unit '{student_qty.unit}' (expected {expected_unit}).",
            }
        # Compare in canonical base units (e.g. -2.48 °C == 270.67 K!)
        diff = abs(stu_base - exp_base)
        # Convert tolerance cleanly into base scale
        tol = max(abs_tol, abs(exp_base) * rel_tol)
        if exp_dim == "temperature":
            tol = max(0.05, rel_tol * max(1.0, abs(expected_value if exp_u != "k" else expected_value - 273.15)))
            # Keep strict! 273.15 K vs 270.67 K differs by 2.48 K >> 0.05 K!
            tol = min(tol, 0.15)
        ok = diff <= tol
        return {
            "value_match": ok,
            "unit_match": True,
            "unit_missing": False,
            "unit_wrong": False,
            "converted_student_value": round(stu_base, 4),
            "reason": (
                f"Correct! Equivalent to {expected_value:g} {expected_unit} (within rounding tolerance)."
                if ok
                else (
                    f"Incorrect numerical result: {student_qty.value:g} {student_qty.unit} "
                    f"(converts to {stu_base:.2f} {'K' if exp_dim=='temperature' else exp_u}), "
                    f"expected {expected_value:g} {expected_unit} (off by {diff:.2f})."
                )
            ),
        }

    # Fallback direct string unit check
    same_u = stu_u == exp_u
    diff = abs(student_qty.value - expected_value)
    mag_ok = diff <= max(abs_tol, abs(expected_value) * rel_tol)
    return {
        "value_match": mag_ok and same_u,
        "unit_match": same_u,
        "unit_missing": False,
        "unit_wrong": not same_u,
        "converted_student_value": student_qty.value,
        "reason": (
            f"Correct ({expected_value:g} {expected_unit})."
            if (mag_ok and same_u)
            else f"Expected {expected_value:g} {expected_unit}, got {student_qty.value:g} {student_qty.unit}."
        ),
    }


@dataclass
class NumericalStep:
    description: str
    marks: float
    kind: str  # "formula" | "intermediate" | "final"
    formula_patterns: list[str] = field(default_factory=list)
    expected_value: float | None = None
    expected_unit: str = ""
    abs_tol: float = 0.05
    rel_tol: float = 0.005


@dataclass
class NumericalSpec:
    problem_type: str
    expected_answer_text: str
    final_value: float
    final_unit: str
    total_marks: float
    steps: list[NumericalStep] = field(default_factory=list)
    common_wrong_values: dict[float, str] = field(default_factory=dict)


def detect_numerical_spec(question_text: str, total_marks: float) -> NumericalSpec | None:
    """Detect and solve well-defined CBSE Class 12 numerical patterns deterministically.

    Currently solves (with exact scientific equations, zero guessing!):
    - Freezing point depression: mass solute (g), molar mass (g/mol), mass solvent (g), Kf (K kg mol⁻¹)
    """
    s = re.sub(r"(\d)\s*[·•]\s*(\d)", r"\1.\2", question_text or "")
    lower = s.lower()

    # Pattern 1: Freezing point of aqueous solution (glucose / non-electrolyte, i = 1)
    if "freezing point" in lower and "kf" in lower and "molar mass" in lower and "water" in lower:
        m_solute = re.search(r"(\d+(?:\.\d+)?)\s*g\s+(?:of\s+)?([a-z]+)", lower)
        m_molar = re.search(r"molar\s+mass\s*=\s*(\d+(?:\.\d+)?)\s*g\s*mol", lower)
        m_solvent = re.search(r"in\s+(\d+(?:\.\d+)?)\s*g\s+(?:of\s+)?water", lower)
        m_kf = re.search(r"kf\s*(?:of\s+water)?\s*=\s*(\d+(?:\.\d+)?)", lower)
        if m_solute and m_molar and m_solvent and m_kf:
            w2 = float(m_solute.group(1))
            m2 = float(m_molar.group(1))
            w1 = float(m_solvent.group(1))
            kf = float(m_kf.group(1))
            if m2 <= 0 or w1 <= 0:
                return None

            moles = w2 / m2
            molality = moles / (w1 / 1000.0)
            delta_tf = kf * molality
            tf_k = 273.15 - delta_tf
            tf_c = -delta_tf

            # Allocate marks cleanly across formula / molality / ΔTf / final answer
            if total_marks >= 3:
                steps = [
                    NumericalStep(
                        description="Formula: ΔTf = Kf × m (and m = n / W_solvent(kg))",
                        marks=round(total_marks * 0.25, 2),
                        kind="formula",
                        formula_patterns=[r"tf\s*=\s*kf", r"δtf", r"delta\s*tf", r"Δtf", r"kf\s*[*×x·]\s*m"],
                    ),
                    NumericalStep(
                        description=f"Molality calculation: m = ({w2:g}/{m2:g}) / ({w1:g}/1000) = {molality:.2f} mol/kg",
                        marks=round(total_marks * 0.25, 2),
                        kind="intermediate",
                        expected_value=round(molality, 3),
                        expected_unit="mol/kg",
                        abs_tol=0.03,
                        rel_tol=0.02,
                    ),
                    NumericalStep(
                        description=f"Depression in freezing point: ΔTf = {kf:g} × {molality:.2f} = {delta_tf:.2f} K",
                        marks=round(total_marks * 0.25, 2),
                        kind="intermediate",
                        expected_value=round(delta_tf, 2),
                        expected_unit="K",
                        abs_tol=0.08,
                        rel_tol=0.02,
                    ),
                    NumericalStep(
                        description=f"Final freezing point: Tf = 273.15 − {delta_tf:.2f} = {tf_k:.2f} K ({tf_c:.2f} °C)",
                        marks=round(total_marks - 3 * round(total_marks * 0.25, 2), 2),
                        kind="final",
                        expected_value=round(tf_k, 2),
                        expected_unit="K",
                        abs_tol=0.10,
                        rel_tol=0.001,
                    ),
                ]
            else:
                steps = [
                    NumericalStep(
                        description=f"Depression in freezing point ΔTf = {delta_tf:.2f} K",
                        marks=round(total_marks * 0.4, 2),
                        kind="intermediate",
                        expected_value=round(delta_tf, 2),
                        expected_unit="K",
                        abs_tol=0.08,
                        rel_tol=0.02,
                    ),
                    NumericalStep(
                        description=f"Final freezing point Tf = 273.15 − {delta_tf:.2f} = {tf_k:.2f} K ({tf_c:.2f} °C)",
                        marks=round(total_marks - round(total_marks * 0.4, 2), 2),
                        kind="final",
                        expected_value=round(tf_k, 2),
                        expected_unit="K",
                        abs_tol=0.10,
                        rel_tol=0.001,
                    ),
                ]

            return NumericalSpec(
                problem_type="freezing_point_depression",
                expected_answer_text=(
                    f"m = ({w2:g}/{m2:g}) / ({w1/1000:g}) = {molality:.2f} mol kg⁻¹; "
                    f"ΔTf = Kf × m = {kf:g} × {molality:.2f} = {delta_tf:.2f} K; "
                    f"Tf = 273.15 K − {delta_tf:.2f} K = {tf_k:.2f} K (or {tf_c:.2f} °C)."
                ),
                final_value=round(tf_k, 2),
                final_unit="K",
                total_marks=total_marks,
                steps=steps,
                common_wrong_values={
                    273.15: "273.15 K is the freezing point of PURE water; you did not subtract ΔTf!",
                    round(273.15 + delta_tf, 2): "Freezing point is depressed (subtract ΔTf from 273.15 K, do not add).",
                    round(delta_tf, 2): f"{delta_tf:.2f} K is ΔTf (depression), not the final freezing point Tf = 273.15 − {delta_tf:.2f} = {tf_k:.2f} K.",
                },
            )

    return None


def evaluate_numerical_answer(
    question_id: int,
    spec: NumericalSpec,
    student_answer: str,
    partial_credit_allowed: bool = True,
) -> dict:
    """Evaluate a student's numerical answer strictly with units, tolerances, and step credit."""
    cleaned = (student_answer or "").strip()
    max_marks = float(spec.total_marks)

    if not cleaned:
        return {
            "question_id": question_id,
            "max_marks": max_marks,
            "marks_awarded": 0.0,
            "awarded_marks": 0.0,
            "is_correct": False,
            "evaluation_method": "numerical_engine",
            "provider_used": "numerical_engine",
            "evaluation_source": "numerical_engine",
            "ai_status": "numerical_evaluated",
            "confidence": 1.0,
            "needs_manual_review": False,
            "review_reason": None,
            "correct_points_identified": [],
            "missing_points": [s.description for s in spec.steps],
            "incorrect_concepts": ["No answer submitted."],
            "explanation": f"Zero marks awarded because no numerical answer was submitted. Expected: {spec.final_value:.2f} {spec.final_unit}.",
            "suggested_answer": spec.expected_answer_text,
            "point_results": [
                {
                    "marking_point_id": None,
                    "point_description": s.description,
                    "max_marks": s.marks,
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": "Not attempted.",
                    "matched_phrase": None,
                }
                for s in spec.steps
            ],
        }

    student_quants = extract_quantities(cleaned)
    lower = cleaned.lower().replace("−", "-").replace("–", "-")

    # Locate student's stated final answer (prefer the last line or value after '=' / 'answer')
    final_line_match = re.findall(r"(?:final\s+answer|freezing\s+point|tf|ans(?:wer)?)\s*[:=]\s*([^\n;]+)", cleaned, re.I)
    candidate_final_quants = extract_quantities(final_line_match[-1]) if final_line_match else []
    if not candidate_final_quants and student_quants:
        candidate_final_quants = [student_quants[-1]]

    # Check common conceptual mistakes strictly!
    incorrect_concepts: list[str] = []
    for wrong_val, wrong_msg in spec.common_wrong_values.items():
        for q in candidate_final_quants:
            # Skip matching 273.15 if student ALSO wrote 270.67 after it; only flag final candidate
            if abs(q.value - wrong_val) <= 0.08:
                # Special check: ensure they didn't mention ΔTf = 2.48 K as an intermediate step when final IS 270.67 K
                if q.unit == "°c" and wrong_val == round(-spec.final_value + 273.15, 2):
                    continue
                incorrect_concepts.append(wrong_msg)
                break

    point_results: list[dict] = []
    correct_points: list[str] = []
    missing_points: list[str] = []
    total_awarded = 0.0

    for step in spec.steps:
        step_award = 0.0
        achieved = False
        feedback = ""
        matched_phrase = None

        if step.kind == "formula":
            hit = any(re.search(pat, lower) for pat in step.formula_patterns)
            if hit:
                step_award = step.marks
                achieved = True
                feedback = "Correct governing formula identified."
                matched_phrase = "Formula matched"
            else:
                feedback = f"Formula not stated ({step.description})."
        elif step.kind == "intermediate":
            if partial_credit_allowed:
                for q in student_quants:
                    cmp = values_match(q, step.expected_value, step.expected_unit, step.rel_tol, step.abs_tol)
                    if cmp["value_match"]:
                        if cmp["unit_missing"] or cmp["unit_wrong"]:
                            step_award = round(step.marks * 0.75, 2)
                            feedback = f"Intermediate value correct, but unit issue: {cmp['reason']}"
                        else:
                            step_award = step.marks
                            achieved = True
                            feedback = cmp["reason"]
                        matched_phrase = f"{q.value:g} {q.unit}".strip()
                        break
                if not matched_phrase:
                    feedback = f"Expected intermediate result: {step.expected_value:g} {step.expected_unit}."
            else:
                feedback = "Partial credit disabled by rubric."
        elif step.kind == "final":
            # Strictly evaluate ONLY against the final candidate(s) (never blindly match an intermediate 273.15 inside subtraction!)
            best_cmp = None
            best_q = None
            for q in candidate_final_quants:
                cmp = values_match(q, step.expected_value, step.expected_unit, step.rel_tol, step.abs_tol)
                if cmp["value_match"]:
                    best_cmp = cmp
                    best_q = q
                    break
            if best_cmp is None and candidate_final_quants:
                best_q = candidate_final_quants[-1]
                best_cmp = values_match(best_q, step.expected_value, step.expected_unit, step.rel_tol, step.abs_tol)

            if best_cmp and best_cmp["value_match"]:
                if best_cmp["unit_missing"]:
                    step_award = round(max(0.0, step.marks - 0.25), 2)
                    achieved = False
                    feedback = best_cmp["reason"]
                    incorrect_concepts.append(f"Missing unit '{step.expected_unit}' on final answer.")
                    matched_phrase = f"{best_q.value:g}"
                elif best_cmp["unit_wrong"]:
                    step_award = round(max(0.0, step.marks - 0.25), 2)
                    achieved = False
                    feedback = best_cmp["reason"]
                    incorrect_concepts.append(f"Incorrect unit '{best_q.unit}' on final answer.")
                    matched_phrase = f"{best_q.value:g} {best_q.unit}"
                else:
                    step_award = step.marks
                    achieved = True
                    feedback = best_cmp["reason"]
                    matched_phrase = f"{best_q.value:g} {best_q.unit}"
            else:
                step_award = 0.0
                achieved = False
                feedback = (
                    best_cmp["reason"]
                    if best_cmp
                    else f"No final numerical value detected. Expected {step.expected_value:g} {step.expected_unit}."
                )

        total_awarded += step_award
        if achieved:
            correct_points.append(step.description)
        else:
            missing_points.append(step.description)

        point_results.append(
            {
                "marking_point_id": None,
                "point_description": step.description,
                "max_marks": step.marks,
                "awarded_marks": round(max(0.0, min(step.marks, step_award)), 2),
                "achieved": achieved,
                "feedback": feedback,
                "matched_phrase": matched_phrase,
            }
        )

    final_marks = round(max(0.0, min(max_marks, total_awarded)), 2)
    is_correct = final_marks >= max_marks * 0.99

    explanation = (
        f"Numerical evaluation ({spec.problem_type.replace('_', ' ')}): awarded {final_marks:g}/{max_marks:g} marks. "
        f"Expected final value: {spec.final_value:.2f} {spec.final_unit} (or equivalent converted unit). "
        f"Note: Verified deterministic calculation — not an official CBSE marking scheme PDF."
    )
    if incorrect_concepts:
        explanation += " Deductions: " + " ".join(incorrect_concepts)

    return {
        "question_id": question_id,
        "max_marks": max_marks,
        "marks_awarded": final_marks,
        "awarded_marks": final_marks,
        "is_correct": is_correct,
        "evaluation_method": "numerical_engine",
        "provider_used": "numerical_engine",
        "evaluation_source": "numerical_engine",
        "ai_status": "numerical_evaluated",
        "confidence": 0.95,
        "needs_manual_review": False,
        "review_reason": None,
        "correct_points_identified": correct_points,
        "missing_points": missing_points,
        "incorrect_concepts": incorrect_concepts,
        "explanation": explanation,
        "suggested_answer": spec.expected_answer_text,
        "point_results": point_results,
    }
