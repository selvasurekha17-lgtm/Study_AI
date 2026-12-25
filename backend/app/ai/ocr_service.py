"""Multi-engine handwritten OCR service (Gemini Vision / PaddleOCR / Tesseract / TrOCR).

Features:
- Sends the ACTUAL preprocessed image bytes (base64 inline_data) to Gemini Vision
  using the API key from backend/.env via `x-goog-api-key` header (never URL query param).
- Auto-detects Tesseract binary on Windows even when not added to PATH.
- Processes multi-page PDFs page-by-page cleanly.
- Never invents or hallucinates missing words; flags low-confidence / unreadable pages
  with explicit manual verification warnings.
- Preserves detailed, secret-safe backend logs (never logs API keys).
"""

from __future__ import annotations

import base64
import json
import logging
import re
import shutil
import time
from pathlib import Path

import httpx

from app.ai.llm_provider import sanitize_error_text
from app.config import settings

logger = logging.getLogger(__name__)

_WINDOWS_TESSERACT_CANDIDATES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def _resolve_tesseract_cmd() -> str | None:
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD
    in_path = shutil.which("tesseract")
    if in_path:
        return in_path
    for cand in _WINDOWS_TESSERACT_CANDIDATES:
        if Path(cand).exists():
            return cand
    return None


def _extract_json(text: str) -> dict | None:
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text or "")
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None
    return None


def _try_gemini_vision(image_path: str) -> tuple[dict | None, str | None]:
    """Extract handwritten/printed text & formulas using Gemini Vision on original/stroke-preserving image bytes.

    Returns (result_dict, error_reason). Never prints or exposes API keys.
    """
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        reason = "GEMINI_API_KEY is not configured in backend/.env."
        logger.info("Gemini Vision OCR skipped: %s", reason)
        return None, reason

    path = Path(image_path)
    if not path.exists():
        return None, f"OCR image file not found: {path.name}"

    model = (settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()
    try:
        img_bytes = path.read_bytes()
        b64_data = base64.b64encode(img_bytes).decode("ascii")
        mime_type = "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

        prompt = (
            "Transcribe ALL visible handwritten or printed answer text in this image VERBATIM.\n"
            "Rules:\n"
            "- The photo may be rotated 90, 180, or 270 degrees; mentally orient it upright before reading.\n"
            "- Preserve chemical formulas, ionic charges, subscripts, superscripts, reaction arrows (→), "
            "mathematical expressions, fractions, units, spelling as written, and line breaks accurately.\n"
            "- Do NOT auto-correct chemistry, physics, math, or spelling mistakes made by the student — "
            "transcribe EXACTLY what is visibly written.\n"
            "- If a word or symbol is unreadable, write [unreadable] — NEVER invent or guess missing words.\n"
            "- Do NOT solve or grade the answer; only transcribe what is visibly written.\n"
            "- Estimate your OCR confidence honestly between 0.0 and 1.0.\n\n"
            "Respond with valid JSON ONLY:\n"
            '{"text": str, "confidence": float, "warnings": [str]}'
        )

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime_type, "data": b64_data}},
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
        }

        max_attempts = 3
        resp = None
        last_reason = None
        for attempt in range(1, max_attempts + 1):
            resp = httpx.post(
                url,
                headers={"x-goog-api-key": api_key},
                json=payload,
                timeout=settings.AI_API_TIMEOUT_SECONDS,
            )
            if resp.status_code < 400:
                last_reason = None
                break

            err_detail = ""
            try:
                body = resp.json()
                if isinstance(body, dict) and isinstance(body.get("error"), dict):
                    err_detail = str(body["error"].get("message", "")).strip()
            except Exception:
                err_detail = ""
            err_detail = sanitize_error_text(err_detail, [api_key])[:180]
            last_reason = f"Gemini Vision HTTP {resp.status_code} (model={model})"
            if err_detail:
                last_reason += f": {err_detail}"

            if resp.status_code in (429, 502, 503, 504) and attempt < max_attempts:
                delay = 1.5 * attempt
                logger.warning(
                    "Gemini Vision OCR transient error (attempt %d/%d) — %s; retrying in %.1fs",
                    attempt,
                    max_attempts,
                    last_reason,
                    delay,
                )
                time.sleep(delay)
                continue
            break

        if last_reason is not None or resp is None:
            reason = last_reason or f"Gemini Vision (model={model}) returned no response."
            logger.warning("Gemini Vision OCR failed — %s", reason)
            return None, reason

        body = resp.json()
        parts = body.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        raw_text = parts[0].get("text", "") if parts else ""
        parsed = _extract_json(raw_text)
        if not parsed:
            reason = f"Gemini Vision (model={model}) returned a non-JSON payload."
            logger.warning("Gemini Vision OCR failed — %s", reason)
            return None, reason

        extracted = str(parsed.get("text", "")).strip()
        try:
            conf = round(max(0.0, min(1.0, float(parsed.get("confidence", 0.0)))), 3)
        except (TypeError, ValueError):
            conf = 0.0
        warnings = [str(w).strip() for w in (parsed.get("warnings") or []) if str(w).strip()]
        if "[unreadable]" in extracted.lower():
            conf = min(conf, 0.55)
            warnings.append("Some handwritten segments were marked [unreadable]. Please verify carefully.")

        is_low = not extracted or conf < 0.65
        msg = (
            "Text extracted with Gemini Vision. Please review carefully and click 'Confirm OCR Text' before submission."
            if not is_low
            else (
                "Low Gemini Vision confidence or unreadable handwriting detected. Please review/correct the text below "
                "and click 'Confirm OCR Text' before submission."
            )
        )
        if warnings:
            msg += " Notes: " + "; ".join(warnings)

        return (
            {
                "engine": f"gemini_vision ({model})",
                "text": extracted,
                "confidence": conf,
                "status": "processed" if (extracted and not is_low) else "manual_required",
                "warnings": warnings,
                "fallback_reason": None,
                "message": msg,
            },
            None,
        )
    except httpx.TimeoutException:
        reason = f"Gemini Vision (model={model}) timed out after {settings.AI_API_TIMEOUT_SECONDS}s."
        logger.warning("Gemini Vision OCR failed — %s", reason)
        return None, reason
    except Exception as exc:
        reason = f"Gemini Vision (model={model}) failed: {sanitize_error_text(str(exc), [api_key])}"
        logger.warning("Gemini Vision OCR failed — %s", reason)
        return None, reason


def _try_paddleocr(image_path: str) -> dict | None:
    try:
        from paddleocr import PaddleOCR  # type: ignore
    except Exception:
        return None
    try:
        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        result = ocr.ocr(image_path, cls=True)
        lines: list[str] = []
        confs: list[float] = []
        for block in result or []:
            for line in block or []:
                if len(line) >= 2 and isinstance(line[1], (list, tuple)):
                    lines.append(str(line[1][0]))
                    confs.append(float(line[1][1]))
        text = "\n".join(lines).strip()
        avg_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        status_val = "processed" if (text and avg_conf >= 0.65) else "manual_required"
        return {
            "engine": "paddleocr",
            "text": text,
            "confidence": avg_conf,
            "status": status_val,
            "warnings": [],
            "message": (
                "Text extracted using PaddleOCR. Review carefully and click 'Confirm OCR Text' before submission."
                if status_val == "processed"
                else "Low PaddleOCR confidence. Please verify/correct the text and click 'Confirm OCR Text'."
            ),
        }
    except Exception as exc:
        logger.warning("PaddleOCR failed: %s", exc)
        return None


def _try_tesseract(image_path: str) -> dict | None:
    tess_cmd = _resolve_tesseract_cmd()
    if not tess_cmd:
        logger.info("Tesseract OCR binary not found in PATH or standard Windows directories.")
        return None
    try:
        import pytesseract
        from PIL import Image

        pytesseract.pytesseract.tesseract_cmd = tess_cmd
        with Image.open(image_path) as img:
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT, config="--oem 3 --psm 6")

        # Reconstruct lines preserving original line breaks
        lines_map: dict[tuple[int, int, int], list[str]] = {}
        confs: list[float] = []
        n = len(data.get("text", []))
        for i in range(n):
            word = str(data["text"][i]).strip()
            if not word:
                continue
            key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
            lines_map.setdefault(key, []).append(word)
            try:
                c = float(data["conf"][i])
                if c >= 0:
                    confs.append(c / 100.0)
            except ValueError:
                pass

        text = "\n".join(" ".join(words) for words in lines_map.values()).strip()
        avg_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        is_low = not text or avg_conf < 0.65
        msg = (
            "Text extracted using local Tesseract OCR. Review carefully (especially equations/handwriting) "
            "and click 'Confirm OCR Text' before submission."
            if not is_low
            else (
                "Tesseract returned low confidence or sparse text. Please review/correct the text below "
                "and click 'Confirm OCR Text' before submission."
            )
        )
        return {
            "engine": "tesseract",
            "text": text,
            "confidence": avg_conf,
            "status": "processed" if (text and not is_low) else "manual_required",
            "warnings": [] if not is_low else ["Low OCR confidence on handwritten strokes."],
            "message": msg,
        }
    except Exception as exc:
        logger.warning("Tesseract OCR execution failed: %s", exc)
        return None


def _try_trocr(image_path: str) -> dict | None:
    if settings.OCR_ENGINE.lower() != "trocr":
        return None
    try:
        from PIL import Image
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel

        processor = TrOCRProcessor.from_pretrained("microsoft/trocr-base-handwritten")
        model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten")
        image = Image.open(image_path).convert("RGB")
        pixel_values = processor(images=image, return_tensors="pt").pixel_values
        generated_ids = model.generate(pixel_values)
        text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0].strip()
        return {
            "engine": "trocr",
            "text": text,
            "confidence": 0.72 if text else 0.0,
            "status": "processed" if text else "manual_required",
            "warnings": [],
            "message": "Text extracted using TrOCR handwritten model. Please verify equations and symbols.",
        }
    except Exception as exc:
        logger.warning("TrOCR failed: %s", exc)
        return None


def extract_text_from_answer_image(image_path: str, vision_image_path: str | None = None) -> dict:
    """Run the configured OCR engine on a single page without ever fabricating text."""
    binary_path = Path(image_path)
    vision_path = Path(vision_image_path) if vision_image_path else binary_path
    if not binary_path.exists() and not vision_path.exists():
        logger.error("OCR input image missing: %s", image_path)
        return {
            "engine": "none",
            "text": "",
            "confidence": 0.0,
            "status": "failed",
            "warnings": [],
            "message": "Preprocessed image file was not found.",
        }

    engine_pref = settings.OCR_ENGINE.lower().strip()
    if engine_pref == "none":
        return {
            "engine": "none",
            "text": "",
            "confidence": 0.0,
            "status": "manual_required",
            "warnings": [],
            "message": (
                "OCR engine is disabled (OCR_ENGINE=none). Your sheet was preprocessed and saved safely; "
                "please transcribe your answer below and click 'Confirm OCR Text'."
            ),
        }

    fallback_reason: str | None = None
    if engine_pref == "gemini":
        candidates = [("gemini", lambda: _try_gemini_vision(str(vision_path)))]
    elif engine_pref == "paddleocr":
        candidates = [("paddleocr", lambda: (_try_paddleocr(str(binary_path)), None))]
    elif engine_pref == "tesseract":
        candidates = [("tesseract", lambda: (_try_tesseract(str(binary_path)), None))]
    elif engine_pref == "trocr":
        candidates = [("trocr", lambda: (_try_trocr(str(vision_path)), None))]
    else:  # auto: Gemini Vision (primary for handwriting + equations) -> PaddleOCR -> Tesseract (fallback only)
        candidates = [
            ("gemini", lambda: _try_gemini_vision(str(vision_path))),
            ("paddleocr", lambda: (_try_paddleocr(str(binary_path)), None)),
            ("tesseract", lambda: (_try_tesseract(str(binary_path)), None)),
        ]

    for label, runner in candidates:
        res, err_reason = runner()
        if res is not None:
            if fallback_reason and label != "gemini":
                res["fallback_reason"] = fallback_reason
                res.setdefault("warnings", []).append(f"Gemini Vision unavailable — fell back to {res['engine']}.")
                res["message"] = (
                    f"Gemini Vision was unavailable ({fallback_reason}), so {res['engine']} was used as fallback. "
                    + res["message"]
                )
            else:
                res.setdefault("fallback_reason", None)
            logger.info(
                "OCR succeeded on %s via engine=%s conf=%.3f chars=%d status=%s fallback=%s",
                binary_path.name,
                res["engine"],
                res["confidence"],
                len(res["text"]),
                res["status"],
                bool(res.get("fallback_reason")),
            )
            return res
        if label == "gemini" and err_reason:
            fallback_reason = err_reason

    logger.error(
        "All OCR engines unavailable for %s (OCR_ENGINE=%s, tesseract_found=%s, gemini_key_set=%s, reason=%s)",
        binary_path.name,
        engine_pref,
        bool(_resolve_tesseract_cmd()),
        bool((settings.GEMINI_API_KEY or "").strip()),
        fallback_reason or "unknown",
    )
    msg = (
        "No OCR engine was able to process this sheet. Verify GEMINI_API_KEY and GEMINI_MODEL in backend/.env "
        "or Tesseract installation, or manually transcribe your answer below."
    )
    if fallback_reason:
        msg = f"{fallback_reason} {msg}"
    return {
        "engine": "unavailable",
        "text": "",
        "confidence": 0.0,
        "status": "manual_required",
        "warnings": ["No OCR engine succeeded."],
        "fallback_reason": fallback_reason,
        "message": msg,
    }


def extract_text_from_uploaded_answer(pages: list[dict]) -> dict:
    """Process one or more preprocessed pages (JPG/PNG/multi-page PDF) and merge cleanly."""
    if not pages:
        return {
            "engine": "none",
            "text": "",
            "confidence": 0.0,
            "status": "failed",
            "page_count": 0,
            "warnings": [],
            "fallback_reason": None,
            "message": "No pages found to run OCR on.",
        }

    page_results = []
    engines_used: list[str] = []
    confs: list[float] = []
    warnings: list[str] = []
    fallback_reasons: list[str] = []

    for p in pages:
        res = extract_text_from_answer_image(
            image_path=p["preprocessed_path"],
            vision_image_path=p.get("vision_path"),
        )
        page_results.append((p["page"], res))
        if res["engine"] not in engines_used:
            engines_used.append(res["engine"])
        if res["text"]:
            confs.append(res["confidence"])
        warnings.extend(res.get("warnings") or [])
        if res.get("fallback_reason"):
            fallback_reasons.append(str(res["fallback_reason"]))

    if len(page_results) == 1:
        single = page_results[0][1]
        single["page_count"] = 1
        return single

    # Multi-page PDF: label each page cleanly
    chunks = []
    for page_num, res in page_results:
        body = res["text"].strip() or "[No readable text extracted on this page]"
        chunks.append(f"--- Page {page_num} ---\n{body}")
    merged_text = "\n\n".join(chunks).strip()
    avg_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
    any_manual = any(res["status"] != "processed" for _, res in page_results)
    final_status = "manual_required" if (any_manual or not confs or avg_conf < 0.65) else "processed"

    msg = (
        f"Processed {len(page_results)} PDF page(s) using {', '.join(engines_used)}. "
        "Please review every page and click 'Confirm OCR Text' before submission."
    )
    if final_status == "manual_required":
        msg += " One or more pages had low confidence — verify carefully."

    return {
        "engine": ", ".join(engines_used),
        "text": merged_text,
        "confidence": avg_conf,
        "status": final_status,
        "page_count": len(page_results),
        "warnings": list(dict.fromkeys(warnings)),
        "fallback_reason": "; ".join(dict.fromkeys(fallback_reasons)) if fallback_reasons else None,
        "message": msg,
    }
