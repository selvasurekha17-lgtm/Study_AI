"""End-to-end tests for handwritten answer OCR (JPG, PNG, multi-page PDF, Tesseract & Gemini Vision).

Tests:
1. Real OpenCV preprocessing + real Tesseract v5.5.3 OCR on a generated JPG image.
2. Real OpenCV preprocessing + real Tesseract v5.5.3 OCR on a generated PNG image.
3. Multi-page PDF preprocessing + OCR across BOTH pages (never drops page 2!).
4. Gemini Vision OCR sends actual base64 `inline_data` image bytes (NOT just filename!) via x-goog-api-key header.
5. Gemini Vision fallback to Tesseract on API failure (429 / timeout).
6. Low-confidence / [unreadable] segments surface manual_required warning without inventing words.
7. Explicit 'Confirm OCR Text' gate: upload returns extracted text WITHOUT auto-confirming into ocr_verified_text;
   only PUT /verify-ocr promotes it for evaluation.
"""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pymupdf
from PIL import Image, ImageDraw, ImageFont

_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'ocr_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["OCR_ENGINE"] = "auto"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.ai.image_preprocess import preprocess_handwritten_pages  # noqa: E402
from app.ai.ocr_service import (  # noqa: E402
    _resolve_tesseract_cmd,
    extract_text_from_uploaded_answer,
)
from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


def _make_text_image_bytes(text: str, fmt: str = "PNG") -> bytes:
    img = Image.new("RGB", (1100, 320), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except Exception:
        font = ImageFont.load_default()
    draw.multiline_text((45, 70), text, fill=(15, 23, 42), font=font, spacing=18)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_two_page_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    for page_text in [
        "Page One Answer:\nChemical energy is converted\ninto electrical energy.",
        "Page Two Answer:\nOxidation occurs at the anode.\nReduction occurs at the cathode.",
    ]:
        page = doc.new_page(width=595, height=400)
        page.insert_text((48, 90), page_text, fontsize=20, fontname="helv", color=(0, 0, 0))
    data = doc.tobytes()
    doc.close()
    return data


class TestHandwrittenOCR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work_dir = Path(_TMPDIR.name) / "ocr_samples"
        cls.work_dir.mkdir(parents=True, exist_ok=True)
        cls.jpg_path = cls.work_dir / "sample.jpg"
        cls.png_path = cls.work_dir / "sample.png"
        cls.pdf_path = cls.work_dir / "sample_2p.pdf"

        cls.jpg_bytes = _make_text_image_bytes("Chemical energy is converted\ninto electrical energy.", "JPEG")
        cls.png_bytes = _make_text_image_bytes("Oxidation occurs at the anode.\nReduction occurs at the cathode.", "PNG")
        cls.pdf_bytes = _make_two_page_pdf_bytes()

        cls.jpg_path.write_bytes(cls.jpg_bytes)
        cls.png_path.write_bytes(cls.png_bytes)
        cls.pdf_path.write_bytes(cls.pdf_bytes)

        cls.client_ctx = TestClient(app)
        cls.client = cls.client_ctx.__enter__()
        login = cls.client.post(
            "/api/v1/auth/login",
            json={"email": settings.DEMO_STUDENT_EMAIL, "password": settings.DEMO_STUDENT_PASSWORD},
        )
        assert login.status_code == 200, login.text
        cls.headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_01_tesseract_auto_detected_and_reads_jpg_and_png(self):
        self.assertIsNotNone(_resolve_tesseract_cmd(), "Expected Tesseract binary to be auto-detected on Windows")

        with patch.object(settings, "OCR_ENGINE", "tesseract"):
            pre_jpg = preprocess_handwritten_pages(str(self.jpg_path), str(self.work_dir / "out_jpg"))
            ocr_jpg = extract_text_from_uploaded_answer(pre_jpg["pages"])
            self.assertEqual(ocr_jpg["engine"], "tesseract")
            self.assertIn("chemical", ocr_jpg["text"].lower())
            self.assertIn("electrical", ocr_jpg["text"].lower())

            pre_png = preprocess_handwritten_pages(str(self.png_path), str(self.work_dir / "out_png"))
            ocr_png = extract_text_from_uploaded_answer(pre_png["pages"])
            self.assertEqual(ocr_png["engine"], "tesseract")
            self.assertIn("oxidation", ocr_png["text"].lower())
            self.assertIn("cathode", ocr_png["text"].lower())

    def test_02_multipage_pdf_processes_every_page_separately(self):
        with patch.object(settings, "OCR_ENGINE", "tesseract"):
            pre_pdf = preprocess_handwritten_pages(str(self.pdf_path), str(self.work_dir / "out_pdf"))
            self.assertEqual(pre_pdf["page_count"], 2)
            self.assertEqual(len(pre_pdf["pages"]), 2)

            ocr_pdf = extract_text_from_uploaded_answer(pre_pdf["pages"])
            self.assertEqual(ocr_pdf["page_count"], 2)
            self.assertIn("--- Page 1 ---", ocr_pdf["text"])
            self.assertIn("--- Page 2 ---", ocr_pdf["text"])
            self.assertIn("chemical", ocr_pdf["text"].lower())
            self.assertIn("cathode", ocr_pdf["text"].lower())

    def test_03_gemini_vision_sends_real_base64_image_bytes_and_handles_unreadable(self):
        captured = {}

        def _fake_post(url, headers=None, json=None, timeout=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            resp = MagicMock(status_code=200)
            resp.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"text": "Fe2+ + MnO4- [unreadable] H2O", "confidence": 0.62, "warnings": ["Arrow unclear"]}'
                                }
                            ]
                        }
                    }
                ]
            }
            return resp

        with patch.object(settings, "OCR_ENGINE", "gemini"), patch.object(
            settings, "GEMINI_API_KEY", "AIzaFakeVisionTestKey1234"
        ), patch("app.ai.ocr_service.httpx.post", side_effect=_fake_post):
            pre_png = preprocess_handwritten_pages(str(self.png_path), str(self.work_dir / "out_gem"))
            res = extract_text_from_uploaded_answer(pre_png["pages"])

        # Assert REAL base64 image data was sent in inline_data, NOT just filename!
        parts = captured["json"]["contents"][0]["parts"]
        inline_part = next(p["inline_data"] for p in parts if "inline_data" in p)
        self.assertEqual(inline_part["mime_type"], "image/png")
        self.assertGreater(len(inline_part["data"]), 500)
        # Assert API key sent via header (never URL query param)
        self.assertNotIn("key=", captured["url"])
        self.assertEqual(captured["headers"].get("x-goog-api-key"), "AIzaFakeVisionTestKey1234")
        # Assert [unreadable] forces manual_required warning
        self.assertEqual(res["status"], "manual_required")
        self.assertLess(res["confidence"], 0.65)
        self.assertIn("[unreadable]", res["text"])

    def test_04_gemini_vision_failure_falls_back_to_tesseract(self):
        fake_429 = MagicMock(status_code=429)
        fake_429.json.return_value = {"error": {"message": "Rate limit exceeded"}}
        with patch.object(settings, "OCR_ENGINE", "auto"), patch.object(
            settings, "GEMINI_API_KEY", "AIzaFakeVisionTestKey1234"
        ), patch("app.ai.ocr_service.time.sleep"), patch(
            "app.ai.ocr_service.httpx.post", return_value=fake_429
        ) as mock_post:
            pre_png = preprocess_handwritten_pages(str(self.png_path), str(self.work_dir / "out_fb"))
            res = extract_text_from_uploaded_answer(pre_png["pages"])
            self.assertEqual(mock_post.call_count, 3)  # retries transient 429 before falling back
            self.assertEqual(res["engine"], "tesseract")
            self.assertIn("oxidation", res["text"].lower())
            self.assertIn("429", res["fallback_reason"])
            self.assertNotIn("AIzaFakeVisionTestKey1234", res["fallback_reason"])

    def test_05_upload_endpoint_enforces_confirm_ocr_text_gate(self):
        # Generate a Chemistry descriptive test
        subjs = self.client.get("/api/v1/subjects", headers=self.headers).json()
        chem = next(s for s in subjs if s["name"] == "Chemistry")
        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={"subject_id": chem["id"], "question_types": ["descriptive"], "num_questions": 1},
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        tid = gen.json()["id"]
        sess = self.client.get(f"/api/v1/tests/{tid}", headers=self.headers).json()
        q = sess["questions"][0]

        with patch.object(settings, "OCR_ENGINE", "tesseract"):
            up = self.client.post(
                f"/api/v1/tests/{tid}/questions/{q['id']}/upload-handwritten?test_question_id={q['test_question_id']}",
                headers=self.headers,
                files={"file": ("ans_2pages.pdf", io.BytesIO(self.pdf_bytes), "application/pdf")},
            )
        self.assertEqual(up.status_code, 200, up.text)
        meta = up.json()
        self.assertEqual(meta["ocr_engine_used"], "tesseract")
        self.assertEqual(meta["page_count"], 2)
        self.assertIn("--- Page 1 ---", meta["ocr_extracted_text"])
        self.assertIn("--- Page 2 ---", meta["ocr_extracted_text"])

        # BEFORE clicking Confirm OCR Text -> saved_answer.ocr_verified_text MUST still be None!
        sess_after = self.client.get(f"/api/v1/tests/{tid}", headers=self.headers).json()
        self.assertIsNone(sess_after["questions"][0]["saved_answer"]["ocr_verified_text"])

        # AFTER clicking Confirm OCR Text -> ocr_verified_text is persisted cleanly!
        conf = self.client.put(
            f"/api/v1/tests/answer-images/{meta['id']}/verify-ocr",
            headers=self.headers,
            json={"ocr_verified_text": meta["ocr_extracted_text"]},
        )
        self.assertEqual(conf.status_code, 200, conf.text)
        sess_confirmed = self.client.get(f"/api/v1/tests/{tid}", headers=self.headers).json()
        self.assertEqual(sess_confirmed["questions"][0]["saved_answer"]["ocr_verified_text"], meta["ocr_extracted_text"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
