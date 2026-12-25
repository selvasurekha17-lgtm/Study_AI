"""OpenCV preprocessing pipeline for handwritten answer sheet JPG, JPEG, PNG & multi-page PDFs."""

from pathlib import Path

import cv2
import numpy as np
import pymupdf
from PIL import Image, ImageOps


def _pdf_pages_to_images(pdf_path: Path, dpi: int = 200) -> list[np.ndarray]:
    """Rasterize EVERY page of a PDF separately at the specified DPI."""
    doc = pymupdf.open(str(pdf_path))
    pages: list[np.ndarray] = []
    try:
        if len(doc) == 0:
            raise ValueError("PDF has no pages.")
        for page in doc:
            pix = page.get_pixmap(dpi=dpi)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
            elif pix.n == 3:
                img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            elif pix.n == 1:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            pages.append(img)
        return pages
    finally:
        doc.close()


def _estimate_skew_angle(binary_inv: np.ndarray) -> float:
    coords = np.column_stack(np.where(binary_inv > 0))
    if len(coords) < 200:
        return 0.0
    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    elif angle > 45:
        angle = 90 - angle
    else:
        angle = -angle
    if abs(angle) > 15:
        return 0.0
    return float(angle)


def _preprocess_single_bgr(bgr: np.ndarray, out_dir: Path, stem: str, page_index: int) -> dict:
    """Save a stroke-preserving color image for Gemini Vision AND a binary image for Tesseract fallback."""
    notes: dict = {"page": page_index, "steps": [], "skew_corrected_deg": 0.0}
    h, w = bgr.shape[:2]
    notes["original_dimensions"] = [int(w), int(h)]

    # Preserve original color & thin handwritten strokes for Gemini Vision.
    # Only gently downscale extremely large photos (> 2048px) with INTER_AREA.
    vision_bgr = bgr
    max_side = max(h, w)
    if max_side > 2048:
        scale = 2048.0 / max_side
        vision_bgr = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        notes["steps"].append("resized_for_vision_ocr")
    else:
        notes["steps"].append("preserved_original_color_for_vision_ocr")

    # Separate Tesseract fallback pipeline (shadow normalization + adaptive threshold)
    tess_bgr = vision_bgr
    gray = cv2.cvtColor(tess_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    dilated = cv2.dilate(gray, np.ones((7, 7), np.uint8))
    bg = cv2.medianBlur(dilated, 21)
    diff = 255 - cv2.absdiff(gray, bg)
    norm = cv2.normalize(diff, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)
    norm_clahe = clahe.apply(norm)
    thresh = cv2.adaptiveThreshold(
        norm_clahe, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
    )
    notes["steps"].append("tesseract_shadow_normalized_adaptive_threshold")

    # Deskew mild tilt on Tesseract binary image only (never warp/blur the Gemini Vision original)
    angle = _estimate_skew_angle(255 - thresh)
    if abs(angle) >= 0.5:
        th, tw = thresh.shape[:2]
        center = (tw // 2, th // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        thresh = cv2.warpAffine(
            thresh, matrix, (tw, th), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )
        notes["skew_corrected_deg"] = round(angle, 2)
        notes["steps"].append(f"tesseract_deskewed_{round(angle, 1)}deg")

    # Readability heuristic
    ink_ratio = float(np.mean(thresh < 128))
    notes["ink_ratio"] = round(ink_ratio, 4)
    notes["readability_warning"] = (
        "Page appears very faint or blank."
        if ink_ratio < 0.003
        else ("Page appears very dark or heavily shadowed." if ink_ratio > 0.45 else None)
    )

    binary_path = out_dir / f"{stem}_p{page_index}_processed.png"
    vision_path = out_dir / f"{stem}_p{page_index}_vision.png"
    cv2.imwrite(str(binary_path), thresh)
    cv2.imwrite(str(vision_path), vision_bgr)
    notes["processed_dimensions"] = [int(vision_bgr.shape[1]), int(vision_bgr.shape[0])]

    return {
        "page": page_index,
        "preprocessed_path": str(binary_path),
        "vision_path": str(vision_path),
        "notes": notes,
    }


def preprocess_handwritten_pages(source_path: str, output_dir: str) -> dict:
    """Preprocess an uploaded JPG, JPEG, PNG, or multi-page PDF into per-page OCR inputs."""
    src = Path(source_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()

    if ext == ".pdf":
        bgr_pages = _pdf_pages_to_images(src, dpi=200)
        base_step = f"rasterized_pdf_{len(bgr_pages)}_pages_at_200dpi"
    else:
        with Image.open(src) as pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            rgb = np.array(pil_img.convert("RGB"))
            bgr_pages = [cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)]
        base_step = "exif_orientation_corrected"

    processed_pages = [
        _preprocess_single_bgr(bgr, out_dir, src.stem, idx)
        for idx, bgr in enumerate(bgr_pages, start=1)
    ]

    warnings = [p["notes"]["readability_warning"] for p in processed_pages if p["notes"].get("readability_warning")]
    first = processed_pages[0]

    return {
        "preprocessed_path": first["preprocessed_path"],
        "vision_path": first["vision_path"],
        "pages": processed_pages,
        "page_count": len(processed_pages),
        "notes": {
            "source_type": ext,
            "page_count": len(processed_pages),
            "steps": [base_step] + first["notes"]["steps"],
            "original_dimensions": first["notes"]["original_dimensions"],
            "processed_dimensions": first["notes"]["processed_dimensions"],
            "skew_corrected_deg": first["notes"]["skew_corrected_deg"],
            "ink_ratio": first["notes"]["ink_ratio"],
            "readability_warning": "; ".join(warnings) if warnings else None,
        },
    }


def preprocess_handwritten_file(source_path: str, output_dir: str) -> dict:
    """Backward-compatible wrapper returning first-page path + full multi-page metadata."""
    return preprocess_handwritten_pages(source_path, output_dir)
