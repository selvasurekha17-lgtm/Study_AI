"""Admin PDF question paper extraction pipeline using PyMuPDF (fitz)."""

import re

from app.ai.similarity import find_best_duplicate

# Matches common CBSE numbering like "1.", "Q1.", "Q. 12)", "14 (a)"
QUESTION_START_RE = re.compile(
    r"^\s*(?:Q\.?\s*)?(\d{1,2})\s*[.)]\s+(.*)$", re.IGNORECASE
)
MARKS_RE = re.compile(
    r"(?:\[\s*(\d)\s*(?:marks?|m)?\s*\]|\(\s*(\d)\s*(?:marks?|m)\s*\))", re.IGNORECASE
)
OPTION_RE = re.compile(r"^\s*\(?([A-Da-d])\)?[.)]\s+(.+)$")


def _infer_question_type(text: str, options: list[dict], marks: int) -> str:
    lower = text.lower()
    if options and len(options) >= 2:
        return "mcq"
    if "case study" in lower or "read the passage" in lower or "following passage" in lower or marks == 4:
        return "case_based"
    if marks == 1:
        return "mcq" if ("which of the following" in lower or options) else "short"
    if marks == 2:
        return "short"
    if any(k in lower for k in ["calculate", "find the value", "compute", "evaluate the integral"]):
        return "numerical"
    return "descriptive"


def _infer_difficulty(marks: int, text: str) -> str:
    lower = text.lower()
    if marks >= 5 or "derive" in lower or "prove that" in lower:
        return "hard"
    if marks <= 1 and not any(k in lower for k in ["calculate", "assertion"]):
        return "easy"
    return "medium"


def _infer_marks(block_text: str) -> int:
    matches = MARKS_RE.findall(block_text)
    for g1, g2 in matches:
        val = int(g1 or g2)
        if 1 <= val <= 5:
            return val
    return 1 if OPTION_RE.search(block_text) else 2


def extract_raw_text_from_pdf(pdf_path: str) -> str:
    import fitz

    doc = fitz.open(pdf_path)
    try:
        pages = [page.get_text("text") for page in doc]
        return "\n".join(pages).strip()
    finally:
        doc.close()


def parse_questions_from_text(
    raw_text: str,
    existing_questions: list[tuple[int, str]] | None = None,
) -> list[dict]:
    """Parse numbered questions, options, and inferred marks from raw PDF text.

    IMPORTANT: Automated extraction is never assumed to be 100% accurate.
    All parsed records are created with status='pending_review' for admin verification.
    """
    existing = existing_questions or []
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

    blocks: list[tuple[str, list[str]]] = []
    current_num: str | None = None
    current_lines: list[str] = []

    for line in lines:
        match = QUESTION_START_RE.match(line)
        if match and len(match.group(2).strip()) > 3:
            if current_num is not None and current_lines:
                blocks.append((current_num, current_lines))
            current_num = match.group(1)
            current_lines = [match.group(2).strip()]
        elif current_num is not None:
            current_lines.append(line)

    if current_num is not None and current_lines:
        blocks.append((current_num, current_lines))

    parsed: list[dict] = []
    for q_num, q_lines in blocks:
        options: list[dict] = []
        stem_lines: list[str] = []
        for ln in q_lines:
            opt_match = OPTION_RE.match(ln)
            if opt_match and len(stem_lines) >= 1:
                options.append(
                    {
                        "option_label": opt_match.group(1).upper(),
                        "option_text": opt_match.group(2).strip(),
                        "is_correct": False,
                    }
                )
            else:
                stem_lines.append(ln)

        full_text = " ".join(stem_lines).strip()
        if len(full_text) < 12:
            continue

        marks = _infer_marks(" ".join(q_lines))
        # Strip trailing marks marker from question stem cleanly
        cleaned_text = MARKS_RE.sub("", full_text).strip()
        q_type = _infer_question_type(cleaned_text, options, marks)
        difficulty = _infer_difficulty(marks, cleaned_text)

        dup_id, sim_score = find_best_duplicate(cleaned_text, existing, threshold=0.78)
        has_eq_or_diag = any(
            token in cleaned_text.lower()
            for token in ["figure", "diagram", "graph", "shown below", "integral", "matrix", "structure of"]
        )

        parsed.append(
            {
                "question_number": f"Q{q_num}",
                "question_text": cleaned_text,
                "question_type": q_type,
                "marks": marks,
                "difficulty": difficulty,
                "options": options[:4],
                "has_diagram_or_equation": has_eq_or_diag,
                "is_duplicate_of_id": dup_id,
                "similarity_score": sim_score if sim_score > 0.25 else 0.0,
            }
        )

    return parsed
