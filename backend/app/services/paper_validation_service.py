"""Automatic PDF integrity, duplicate, Class 12, and subject-content validation service.

Guarantees:
- Verifies real PDF structure with PyMuPDF (`fitz`).
- Computes SHA-256 hash & checks duplicates against BOTH submissions & central question_papers.
- Detects unsupported scripts/subjects (e.g., Tamil, Hindi, Telugu, History, Geography, Economics, etc.).
- Classifies supported subjects (Physics, Chemistry, Mathematics, Biology, Computer Science, English)
  via domain keywords first, falling back to minimal Gemini excerpt classification (max 1,200 chars)
  only when ambiguous and GEMINI_API_KEY is configured.
- Never silently rejects unclear/low-OCR papers — marks them `needs_manual_review`.
- Cleans up nothing itself; caller removes the temp file on hard rejection.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.ai.llm_provider import sanitize_error_text
from app.ai.similarity import find_best_duplicate
from app.config import settings
from app.models.contributions import QuestionPaperSubmission
from app.models.question import QuestionPaper

logger = logging.getLogger(__name__)

SUPPORTED_SUBJECTS = (
    "Physics",
    "Chemistry",
    "Mathematics",
    "Biology",
    "Computer Science",
    "English",
)

SUPPORTED_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Physics": (
        "physics", "electric field", "gauss law", "coulomb", "magnetic field", "flux",
        "faraday", "ohm", "kirchhoff", "wheatstone", "capacitor", "inductor", "inductance",
        "resistor", "refraction", "diffraction", "interference", "photoelectric", "de broglie",
        "bohr", "semiconductor", "diode", "lens", "prism", "focal length", "momentum",
        "electrostatics", "optics", "042", "wave optics", "dipole", "potential difference",
    ),
    "Chemistry": (
        "chemistry", "molarity", "molality", "raoult", "colligative", "nernst",
        "electrochemical", "electrode", "faraday constant", "kinetics", "rate constant",
        "half-life", "arrhenius", "lanthanoid", "coordination compound", "ligand",
        "iupac", "aldol", "cannizzaro", "sn1", "sn2", "haloalkane", "ketone", "aldehyde",
        "carboxylic", "amine", "biomolecule", "oxidation", "reduction", "043", "molar mass",
    ),
    "Mathematics": (
        "mathematics", "matrix", "matrices", "determinant", "inverse matrix", "derivative",
        "differentiability", "continuity", "integral", "integration", "differential equation",
        "vector", "dot product", "cross product", "3d geometry", "skew lines", "probability",
        "bayes", "conditional probability", "linear programming", "sin x", "cos x", "dy/dx",
        "eigen", "041", "function f(x)", "integrate",
    ),
    "Biology": (
        "biology", "dna", "rna", "transcription", "translation", "replication", "lac operon",
        "pcr", "plasmid", "restriction enzyme", "recombinant", "endosperm", "pollination",
        "fertilization", "mendel", "chromosome", "genotype", "phenotype", "ecosystem",
        "trophic level", "biodiversity", "antibody", "immune", "embryo", "044", "allele",
        "gamete", "polymerase", "mitosis", "meiosis",
    ),
    "Computer Science": (
        "computer science", "python", "sql", "select ", "group by", "having ", "primary key",
        "foreign key", "stack", "lifo", "fifo", "queue", "binary file", "pickle", "csv",
        "def ", "print(", "network topology", "tcp/ip", "http", "https", "router", "switch",
        "mysql", "dataframe", "tuple", "dictionary", "083", "exception handling", "recursion",
    ),
    "English": (
        "english", "flamingo", "vistas", "last lesson", "lost spring", "deep water",
        "rattrap", "indigo", "my mother at sixty-six", "keeping quiet", "a thing of beauty",
        "aunt jennifer", "third level", "tiger king", "letter to the editor", "notice writing",
        "report writing", "comprehension", "unseen passage", "poetic device", "simile",
        "metaphor", "alliteration", "301", "extract given below", "section a reading",
    ),
}

UNSUPPORTED_SCRIPTS: list[tuple[str, str]] = [
    ("Tamil", r"[\u0B80-\u0BFF]"),
    ("Hindi", r"[\u0900-\u097F]"),
    ("Telugu", r"[\u0C00-\u0C7F]"),
    ("Malayalam", r"[\u0D00-\u0D7F]"),
    ("Kannada", r"[\u0C80-\u0CFF]"),
    ("Bengali", r"[\u0980-\u09FF]"),
    ("Gujarati", r"[\u0A80-\u0AFF]"),
    ("Punjabi", r"[\u0A00-\u0A7F]"),
]

UNSUPPORTED_KEYWORD_SUBJECTS: dict[str, tuple[str, ...]] = {
    "Tamil": ("tamil", "தமிழ்", "செய்யுள்", "உரைநடை", "இலக்கணம்", "thirukkural", "sangam"),
    "Hindi": ("hindi", "हिन्दी", "हिंदी", "आरोह", "वितान"),
    "History": ("history", "harappan", "mughal empire", "mahajanapada", "ashoka", "027"),
    "Geography": ("geography", "human geography", "demographic transition", "029"),
    "Economics": ("macroeconomics", "microeconomics", "gdp", "aggregate demand", "monetary policy", "030"),
    "Accountancy": ("accountancy", "balance sheet", "journal entry", "goodwill", "debentures", "055"),
    "Business Studies": ("business studies", "fayol", "taylor scientific management", "054"),
    "Political Science": ("political science", "cold war", "united nations security council", "028"),
    "Sanskrit": ("sanskrit", "संस्कृत"),
    "French": ("french", "compréhension écrite", "018"),
}

QUESTION_PAPER_MARKERS = (
    "time allowed", "maximum marks", "general instructions", "question paper",
    "section a", "section b", "section c", "q1", "q.1", "marks", "all questions are compulsory",
    "choose the correct", "answer the following", "roll no", "set -", "set-",
)

CLASS_12_MARKERS = (
    "class xii", "class 12", "class-12", "class-xii", "senior school certificate",
    "std xii", "standard xii", "12th", "xii",
)

OTHER_CLASS_MARKERS = (
    "class xi", "class 11", "class x ", "class 10", "class ix", "class 9", "class 8", "class viii",
)


@dataclass
class ValidationOutcome:
    accepted_for_review: bool
    validation_status: str  # valid | needs_manual_review | unsupported_subject | subject_mismatch | unrelated | duplicate | invalid_pdf
    detected_subject: str | None
    detected_class: str | None
    confidence: float
    message: str
    extracted_text: str
    file_hash: str
    duplicate_ref: str | None = None


def compute_sha256_file(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_pdf_preview_text(file_path: str, max_pages: int = 4) -> tuple[str, int]:
    """Validate PDF structure & extract text from first pages via PyMuPDF (with OCR fallback for scanned PDFs)."""
    import fitz

    try:
        doc = fitz.open(file_path)
    except Exception as exc:
        raise ValueError(f"Corrupt or unreadable PDF structure: {exc}") from exc

    try:
        if doc.needs_pass:
            raise ValueError("Password-protected PDFs cannot be processed. Please upload an unlocked PDF.")
        page_count = doc.page_count
        if page_count < 1:
            raise ValueError("Uploaded PDF contains no pages.")
        chunks = []
        for idx in range(min(page_count, max_pages)):
            chunks.append(doc[idx].get_text("text") or "")
        text = "\n".join(chunks).strip()
    finally:
        doc.close()

    # Fallback OCR only if embedded text is almost empty (scanned PDF)
    if len(text) < 40:
        try:
            from app.ai.ocr_service import extract_text_from_uploaded_answer

            ocr = extract_text_from_uploaded_answer([file_path])
            ocr_text = (ocr.get("text") or "").strip()
            if ocr_text:
                text = ocr_text
        except Exception as exc:
            logger.info("Optional scanned-PDF OCR skipped: %s", exc)

    return text, page_count


def _classify_with_gemini_excerpt(excerpt: str) -> dict | None:
    """Minimal external classification using ONLY a <=1200-char excerpt (never the entire document)."""
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key or len(excerpt.strip()) < 30:
        return None
    model = (settings.GEMINI_MODEL or "gemini-2.5-flash").strip()
    snippet = excerpt[:1200]
    prompt = (
        "Classify this short excerpt from an uploaded school exam PDF.\n"
        "Respond with JSON ONLY:\n"
        '{"detected_subject": str, "is_supported_subject": bool, "detected_class": str, '
        '"is_question_paper": bool, "confidence": float, "reason": str}\n'
        "Supported subjects are strictly: Physics, Chemistry, Mathematics, Biology, Computer Science, English.\n"
        f"Excerpt:\n{snippet}"
    )
    try:
        resp = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            },
            timeout=12.0,
        )
        if resp.status_code >= 400:
            return None
        parts = (resp.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        raw = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
        parsed = json.loads(raw) if raw.startswith("{") else None
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        logger.info("Gemini classification skipped: %s", sanitize_error_text(str(exc), [api_key]))
        return None


def validate_student_paper(
    db: Session,
    file_path: str,
    selected_subject_name: str,
    original_filename: str = "",
) -> ValidationOutcome:
    file_hash = compute_sha256_file(file_path)

    # 1. Exact duplicate check against existing submissions (pending/under_review/approved)
    dup_sub = (
        db.query(QuestionPaperSubmission)
        .filter(
            QuestionPaperSubmission.file_hash == file_hash,
            QuestionPaperSubmission.submission_status.in_(
                ["pending_review", "under_review", "approved"]
            ),
        )
        .first()
    )
    if dup_sub:
        return ValidationOutcome(
            accepted_for_review=False,
            validation_status="duplicate",
            detected_subject=dup_sub.detected_subject,
            detected_class=dup_sub.detected_class,
            confidence=1.0,
            message=(
                f"This exact question paper has already been submitted "
                f"(status: {dup_sub.submission_status.replace('_', ' ')}). "
                "Duplicate uploads are not allowed."
            ),
            extracted_text="",
            file_hash=file_hash,
            duplicate_ref=f"submission:{dup_sub.id}",
        )

    # 2. Exact duplicate hash check against stored central question_papers
    for p in db.query(QuestionPaper).filter(QuestionPaper.stored_file_path.isnot(None)).all():
        sp = Path(p.stored_file_path)
        if sp.exists():
            try:
                if compute_sha256_file(str(sp)) == file_hash:
                    return ValidationOutcome(
                        accepted_for_review=False,
                        validation_status="duplicate",
                        detected_subject=None,
                        detected_class="Class 12",
                        confidence=1.0,
                        message=(
                            f"This question paper already exists in Study_AI's repository "
                            f"('{p.title}'). Duplicate uploads are not allowed."
                        ),
                        extracted_text="",
                        file_hash=file_hash,
                        duplicate_ref=f"paper:{p.id}",
                    )
            except OSError:
                continue

    # 3. Validate PDF structure & extract preview text
    try:
        extracted_text, _page_count = extract_pdf_preview_text(file_path, max_pages=4)
    except ValueError as exc:
        return ValidationOutcome(
            accepted_for_review=False,
            validation_status="invalid_pdf",
            detected_subject=None,
            detected_class=None,
            confidence=1.0,
            message=str(exc),
            extracted_text="",
            file_hash=file_hash,
        )

    combined = f"{original_filename}\n{extracted_text}"
    lower = combined.lower()

    # 4. Content similarity check against central repository extracted text
    if len(extracted_text) >= 120:
        existing_texts = [
            (p.id, p.extracted_raw_text[:2000])
            for p in db.query(QuestionPaper)
            .filter(QuestionPaper.extracted_raw_text.isnot(None))
            .all()
            if p.extracted_raw_text and len(p.extracted_raw_text) >= 120
        ]
        if existing_texts:
            dup_id, sim = find_best_duplicate(extracted_text[:2000], existing_texts, threshold=0.88)
            if dup_id is not None:
                return ValidationOutcome(
                    accepted_for_review=False,
                    validation_status="duplicate",
                    detected_subject=None,
                    detected_class="Class 12",
                    confidence=round(float(sim), 2),
                    message=(
                        "This question paper appears highly similar to a paper already available "
                        f"in Study_AI's repository (similarity {int(sim * 100)}%). Duplicate uploads are blocked."
                    ),
                    extracted_text=extracted_text[:8000],
                    file_hash=file_hash,
                    duplicate_ref=f"paper:{dup_id}",
                )

    # 5. Sparse/scanned PDF with very little text -> accept for manual admin review (never falsely reject!)
    if len(extracted_text.strip()) < 30:
        return ValidationOutcome(
            accepted_for_review=True,
            validation_status="needs_manual_review",
            detected_subject=None,
            detected_class=None,
            confidence=0.2,
            message=(
                "Low embedded text detected (likely a scanned PDF). "
                "Submitted for manual administrator review."
            ),
            extracted_text=extracted_text,
            file_hash=file_hash,
        )

    # 6. Check unsupported regional scripts (e.g., Tamil, Hindi, Telugu, etc.)
    for lang_name, pattern in UNSUPPORTED_SCRIPTS:
        hits = len(re.findall(pattern, extracted_text))
        if hits >= 8:
            if selected_subject_name.lower() == lang_name.lower():
                msg = (
                    f"Subject Not Supported\n\n{lang_name} is currently not available on Study_AI. "
                    "Please upload a question paper belonging to one of our supported subjects."
                )
            else:
                msg = (
                    "The uploaded document does not appear to match the selected subject. "
                    f"Detected {lang_name} content, which is currently not supported on Study_AI. "
                    "Please verify the subject and upload the correct question paper."
                )
            return ValidationOutcome(
                accepted_for_review=False,
                validation_status="unsupported_subject",
                detected_subject=lang_name,
                detected_class=None,
                confidence=0.95,
                message=msg,
                extracted_text=extracted_text[:8000],
                file_hash=file_hash,
            )

    # 7. Check unsupported subject keywords (e.g., Tamil transliterated, History, Economics, etc.)
    unsupported_scores: dict[str, int] = {}
    for subj, kws in UNSUPPORTED_KEYWORD_SUBJECTS.items():
        score = sum(1 for kw in kws if kw in lower)
        if score > 0:
            unsupported_scores[subj] = score

    # 8. Score all 6 supported subjects
    supported_scores: dict[str, int] = {}
    for subj, kws in SUPPORTED_KEYWORDS.items():
        supported_scores[subj] = sum(1 for kw in kws if kw in lower)

    best_supported = max(supported_scores, key=lambda k: supported_scores[k])
    best_supported_score = supported_scores[best_supported]
    selected_score = supported_scores.get(selected_subject_name, 0)

    best_unsupported = (
        max(unsupported_scores, key=lambda k: unsupported_scores[k])
        if unsupported_scores
        else None
    )
    best_unsupported_score = unsupported_scores[best_unsupported] if best_unsupported else 0

    is_question_paper = sum(1 for m in QUESTION_PAPER_MARKERS if m in lower) >= 1
    detected_class = "Class 12" if any(m in lower for m in CLASS_12_MARKERS) else (
        "Other Class" if any(m in lower for m in OTHER_CLASS_MARKERS) else None
    )

    # Clear unsupported subject dominates
    if best_unsupported and best_unsupported_score >= 2 and best_unsupported_score > best_supported_score:
        if selected_subject_name.lower() == best_unsupported.lower():
            msg = (
                f"Subject Not Supported\n\n{best_unsupported} is currently not available on Study_AI. "
                "Please upload a question paper belonging to one of our supported subjects."
            )
        else:
            msg = (
                "The uploaded document does not appear to match the selected subject. "
                f"Detected {best_unsupported} content, which is currently not supported on Study_AI. "
                "Please verify the subject and upload the correct question paper."
            )
        return ValidationOutcome(
            accepted_for_review=False,
            validation_status="unsupported_subject",
            detected_subject=best_unsupported,
            detected_class=detected_class,
            confidence=min(0.95, 0.55 + best_unsupported_score * 0.1),
            message=msg,
            extracted_text=extracted_text[:8000],
            file_hash=file_hash,
        )

    # Clear subject mismatch between two supported subjects
    if best_supported_score >= 3 and best_supported != selected_subject_name and selected_score <= 1:
        return ValidationOutcome(
            accepted_for_review=False,
            validation_status="subject_mismatch",
            detected_subject=best_supported,
            detected_class=detected_class,
            confidence=min(0.95, 0.55 + best_supported_score * 0.08),
            message=(
                "The uploaded document does not appear to match the selected subject. "
                f"It appears to be a {best_supported} paper, not {selected_subject_name}. "
                "Please verify the subject and upload the correct question paper."
            ),
            extracted_text=extracted_text[:8000],
            file_hash=file_hash,
        )

    # High-confidence valid match with selected subject
    if selected_score >= 3 or (selected_score >= 2 and is_question_paper):
        conf = min(0.96, 0.55 + selected_score * 0.08 + (0.08 if is_question_paper else 0.0))
        return ValidationOutcome(
            accepted_for_review=True,
            validation_status="valid",
            detected_subject=selected_subject_name,
            detected_class=detected_class or "Class 12",
            confidence=round(conf, 2),
            message=(
                f"Validated as a {selected_subject_name} question paper "
                f"({detected_class or 'Class 12 unconfirmed'}). Queued for admin review."
            ),
            extracted_text=extracted_text[:8000],
            file_hash=file_hash,
        )

    # Ambiguous text -> try minimal Gemini excerpt classification if configured
    ai_cls = _classify_with_gemini_excerpt(extracted_text)
    if ai_cls:
        ai_subj = str(ai_cls.get("detected_subject") or "").strip()
        ai_supported = bool(ai_cls.get("is_supported_subject", False))
        ai_is_qp = bool(ai_cls.get("is_question_paper", True))
        try:
            ai_conf = max(0.0, min(1.0, float(ai_cls.get("confidence", 0.5))))
        except (TypeError, ValueError):
            ai_conf = 0.5
        ai_class = str(ai_cls.get("detected_class") or detected_class or "").strip() or None

        if ai_conf >= 0.72 and not ai_is_qp:
            return ValidationOutcome(
                accepted_for_review=False,
                validation_status="unrelated",
                detected_subject=ai_subj or "Unrelated",
                detected_class=ai_class,
                confidence=round(ai_conf, 2),
                message=(
                    "The uploaded document does not appear to be an academic question paper. "
                    "Please upload a valid Class 12 question paper PDF."
                ),
                extracted_text=extracted_text[:8000],
                file_hash=file_hash,
            )

        if ai_conf >= 0.72 and ai_subj and not ai_supported:
            return ValidationOutcome(
                accepted_for_review=False,
                validation_status="unsupported_subject",
                detected_subject=ai_subj,
                detected_class=ai_class,
                confidence=round(ai_conf, 2),
                message=(
                    f"Subject Not Supported\n\n{ai_subj} is currently not available on Study_AI. "
                    "Please upload a question paper belonging to one of our supported subjects."
                ),
                extracted_text=extracted_text[:8000],
                file_hash=file_hash,
            )

        if ai_conf >= 0.72 and ai_subj in SUPPORTED_SUBJECTS and ai_subj != selected_subject_name:
            return ValidationOutcome(
                accepted_for_review=False,
                validation_status="subject_mismatch",
                detected_subject=ai_subj,
                detected_class=ai_class,
                confidence=round(ai_conf, 2),
                message=(
                    "The uploaded document does not appear to match the selected subject. "
                    f"Detected {ai_subj} instead of {selected_subject_name}. "
                    "Please verify the subject and upload the correct question paper."
                ),
                extracted_text=extracted_text[:8000],
                file_hash=file_hash,
            )

        if ai_conf >= 0.65 and ai_subj == selected_subject_name and ai_is_qp:
            return ValidationOutcome(
                accepted_for_review=True,
                validation_status="valid",
                detected_subject=ai_subj,
                detected_class=ai_class or "Class 12",
                confidence=round(ai_conf, 2),
                message=f"Validated via AI classification as {ai_subj}. Queued for admin review.",
                extracted_text=extracted_text[:8000],
                file_hash=file_hash,
            )

    # Clearly unrelated (zero subject keywords AND zero question paper markers AND enough text)
    if (
        best_supported_score == 0
        and best_unsupported_score == 0
        and not is_question_paper
        and len(extracted_text.strip()) >= 100
    ):
        return ValidationOutcome(
            accepted_for_review=False,
            validation_status="unrelated",
            detected_subject="Unrelated",
            detected_class=None,
            confidence=0.8,
            message=(
                "The uploaded PDF does not appear to be a Class 12 question paper for "
                f"{selected_subject_name}. Please upload the correct question paper."
            ),
            extracted_text=extracted_text[:8000],
            file_hash=file_hash,
        )

    # Unclear classification -> queue for manual admin review (do NOT falsely reject valid papers!)
    return ValidationOutcome(
        accepted_for_review=True,
        validation_status="needs_manual_review",
        detected_subject=best_supported if best_supported_score > 0 else None,
        detected_class=detected_class,
        confidence=round(min(0.55, 0.25 + selected_score * 0.1), 2),
        message=(
            "Automatic subject detection was inconclusive. Your paper has been submitted "
            "for manual administrator review."
        ),
        extracted_text=extracted_text[:8000],
        file_hash=file_hash,
    )
