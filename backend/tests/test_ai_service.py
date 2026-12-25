"""Tests for secure external AI API integration, error handling, and secret non-leakage."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx

_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'ai_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"
os.environ["OPENAI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import joinedload  # noqa: E402

from app.ai.ai_service import evaluate_descriptive_with_ai, get_ai_configuration_status  # noqa: E402
from app.ai.evaluator import evaluate_descriptive  # noqa: E402
from app.ai.llm_provider import sanitize_error_text  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.question import MarkingScheme, Question  # noqa: E402


class TestExternalAIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_ctx = TestClient(app)
        cls.client = cls.client_ctx.__enter__()
        login = cls.client.post(
            "/api/v1/auth/login",
            json={"email": settings.DEMO_STUDENT_EMAIL, "password": settings.DEMO_STUDENT_PASSWORD},
        )
        assert login.status_code == 200, login.text
        cls.headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        db = SessionLocal()
        try:
            cls.sample_q = (
                db.query(Question)
                .options(joinedload(Question.marking_scheme).joinedload(MarkingScheme.points))
                .filter(Question.question_text.like("%working principle of an electrochemical cell%"))
                .first()
            )
            assert cls.sample_q is not None
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_01_missing_key_returns_clear_config_message(self):
        with patch.object(settings, "LLM_PROVIDER", "openai"), patch.object(
            settings, "OPENAI_API_KEY", ""
        ):
            st = get_ai_configuration_status()
            self.assertFalse(st["configured"])
            self.assertEqual(st["status"], "configuration_required")
            self.assertIn("OPENAI_API_KEY", st["message"])

            # API endpoint returns 503 with clear notice instead of fake evaluation
            resp = self.client.post(
                "/api/v1/ai/evaluate",
                headers=self.headers,
                json={
                    "question_id": self.sample_q.id,
                    "student_answer": "Chemical energy is converted into electrical energy.",
                },
            )
            self.assertEqual(resp.status_code, 503)
            self.assertEqual(resp.json()["detail"]["status"], "configuration_required")

            # Evaluator falls back transparently and reports deterministic method + notice
            ev = evaluate_descriptive(
                self.sample_q, "Chemical energy is converted into electrical energy."
            )
            self.assertEqual(ev["evaluation_method"], "deterministic_rubric")
            self.assertEqual(ev["ai_status"], "configuration_required")
            self.assertIn("OPENAI_API_KEY", ev["review_reason"])

    def test_02_invalid_api_key_handled_without_leaking_secret(self):
        fake_secret = "sk-test-SUPERSECRETKEY1234567890"
        mock_resp = MagicMock(status_code=401)

        with patch.object(settings, "LLM_PROVIDER", "openai"), patch.object(
            settings, "OPENAI_API_KEY", fake_secret
        ), patch("app.ai.llm_provider.httpx.post", return_value=mock_resp):
            res = evaluate_descriptive_with_ai(
                self.sample_q, self.sample_q.marking_scheme, "Sample answer."
            )
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "invalid_api_key")
            self.assertNotIn(fake_secret, str(res))

            # Status endpoint never leaks any portion of the key
            st_resp = self.client.get("/api/v1/ai/status", headers=self.headers)
            self.assertEqual(st_resp.status_code, 200)
            self.assertNotIn(fake_secret, st_resp.text)
            self.assertNotIn("SUPERSECRET", st_resp.text)

    def test_03_rate_limit_network_error_and_timeout_handled(self):
        with patch.object(settings, "LLM_PROVIDER", "openai"), patch.object(
            settings, "OPENAI_API_KEY", "sk-dummy-key-for-mock"
        ):
            with patch(
                "app.ai.llm_provider.httpx.post",
                return_value=MagicMock(status_code=429),
            ):
                r429 = evaluate_descriptive_with_ai(
                    self.sample_q, self.sample_q.marking_scheme, "Sample answer."
                )
                self.assertEqual(r429["status"], "rate_limited")

            with patch(
                "app.ai.llm_provider.httpx.post",
                side_effect=httpx.ConnectError("DNS lookup failed"),
            ):
                rnet = evaluate_descriptive_with_ai(
                    self.sample_q, self.sample_q.marking_scheme, "Sample answer."
                )
                self.assertEqual(rnet["status"], "network_error")

            with patch(
                "app.ai.llm_provider.httpx.post",
                side_effect=httpx.ReadTimeout("timed out"),
            ):
                rto = evaluate_descriptive_with_ai(
                    self.sample_q, self.sample_q.marking_scheme, "Sample answer."
                )
                self.assertEqual(rto["status"], "timeout")

    def test_04_secret_sanitizer_redacts_keys_and_bearer_tokens(self):
        raw = "Request failed for https://example.com?key=AIzaSyABC1234567890 with Bearer sk-proj-99999999999"
        cleaned = sanitize_error_text(raw)
        self.assertNotIn("AIzaSyABC1234567890", cleaned)
        self.assertNotIn("sk-proj-99999999999", cleaned)
        self.assertIn("[REDACTED]", cleaned)

    def test_05_mocked_ai_returns_structured_cbse_rubric_result(self):
        pts = self.sample_q.marking_scheme.points
        fake_llm_json = {
            "point_results": [
                {
                    "marking_point_id": pts[0].id,
                    "awarded_marks": 5.0,  # intentionally over max to verify clamping!
                    "achieved": True,
                    "feedback": "Clearly states chemical to electrical energy conversion.",
                    "matched_phrase": "chemical energy is converted into electrical energy",
                },
                {
                    "marking_point_id": pts[1].id,
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": "Did not state oxidation occurs at the anode.",
                    "matched_phrase": None,
                },
                {
                    "marking_point_id": pts[2].id,
                    "awarded_marks": 0.0,
                    "achieved": False,
                    "feedback": "Did not state reduction occurs at the cathode.",
                    "matched_phrase": None,
                },
            ],
            "incorrect_concepts": [],
            "explanation": "Awarded 1/3: energy conversion present; anode/cathode roles missing.",
            "confidence": 0.94,
        }
        import json

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": json.dumps(fake_llm_json)}}]
        }

        with patch.object(settings, "LLM_PROVIDER", "openai"), patch.object(
            settings, "OPENAI_API_KEY", "sk-mock-valid-key-12345"
        ), patch("app.ai.llm_provider.httpx.post", return_value=mock_resp):
            resp = self.client.post(
                "/api/v1/ai/evaluate",
                headers=self.headers,
                json={
                    "question_id": self.sample_q.id,
                    "student_answer": "Chemical energy is converted into electrical energy.",
                },
            )
            self.assertEqual(resp.status_code, 200, resp.text)
            body = resp.json()
            self.assertEqual(body["marks_awarded"], 1.0)  # clamped from 5.0 -> 1.0!
            self.assertEqual(body["max_marks"], 3.0)
            self.assertEqual(len(body["correct_points_identified"]), 1)
            self.assertEqual(len(body["missing_points"]), 2)
            self.assertEqual(body["incorrect_concepts"], [])
            self.assertEqual(body["confidence"], 0.94)
            self.assertEqual(body["provider_used"], "openai")
            self.assertNotIn("sk-mock-valid-key-12345", resp.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
