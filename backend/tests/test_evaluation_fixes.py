"""Comprehensive test suite for all 5 evaluation & extraction fixes:
1. Corrupted chemical equation detection & normalization.
2. Numerical evaluation (correct, wrong 273.15 K, equivalent °C unit, missing unit, partial calc, empty).
3. Missing marking schemes (with AI-assisted mode vs unconfigured honest manual review).
4. Gemini API integration, connectivity check, and failure fallback transparency.
5. Detailed 8-field student feedback.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx

_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'eval_fixes.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"
os.environ["GEMINI_API_KEY"] = ""

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.ai.ai_service import (  # noqa: E402
    evaluate_without_official_rubric_with_ai,
    verify_ai_connectivity,
)
from app.ai.equation_validator import detect_equation_corruption, normalize_scientific_text  # noqa: E402
from app.ai.evaluator import evaluate_descriptive  # noqa: E402
from app.ai.numerical_evaluator import detect_numerical_spec, evaluate_numerical_answer  # noqa: E402
from app.config import settings  # noqa: E402
from app.models.question import Question  # noqa: E402


FREEZING_Q_TEXT = (
    "Calculate the freezing point of a solution containing 60 g of glucose "
    "(Molar mass = 180 g mol–1) in 250 g of water. (Kf of water = 1·86 K kg mol–1)"
)


class TestEvaluationAndExtractionFixes(unittest.TestCase):
    def test_01_corrupted_chemical_equation_detected(self):
        bad_eq = "Fe2+ + MnO + H+ MnO + H2O + I−"
        corrupted, reasons = detect_equation_corruption(bad_eq)
        self.assertTrue(corrupted)
        self.assertTrue(len(reasons) >= 1)

        # Normalization fixes decimal dots and E° without fabricating missing subscripts
        norm = normalize_scientific_text("Kf = 1·86 K kg mol–1, Eo = 0.76 V")
        self.assertIn("1.86", norm)
        self.assertIn("mol⁻¹", norm)
        self.assertIn("E°", norm)

        # Valid determinant question must NOT be falsely flagged
        valid_det = "If A and B are square matrices of order 3 such that |A| = 4 and |B| = 7, then |2AB| is :"
        is_bad, _ = detect_equation_corruption(valid_det)
        self.assertFalse(is_bad)

    def test_02_numerical_correct_answer_and_equivalent_unit(self):
        spec = detect_numerical_spec(FREEZING_Q_TEXT, 3.0)
        self.assertIsNotNone(spec)
        self.assertAlmostEqual(spec.final_value, 270.67, places=2)

        # Full step-by-step correct answer in Kelvin
        ans_k = (
            "ΔTf = Kf × m. "
            "m = (60/180) / 0.25 = 1.33 mol/kg. "
            "ΔTf = 1.86 × 1.33 = 2.48 K. "
            "Tf = 273.15 - 2.48 = 270.67 K"
        )
        res_k = evaluate_numerical_answer(101, spec, ans_k)
        self.assertEqual(res_k["awarded_marks"], 3.0)
        self.assertTrue(res_k["is_correct"])
        self.assertEqual(res_k["evaluation_method"], "numerical_engine")

        # Equivalent temperature unit (-2.48 °C == 270.67 K!)
        ans_c = (
            "ΔTf = Kf × m. "
            "m = 1.33 mol/kg. "
            "ΔTf = 2.48 K. "
            "Freezing point = -2.48 °C"
        )
        res_c = evaluate_numerical_answer(101, spec, ans_c)
        self.assertEqual(res_c["awarded_marks"], 3.0)
        self.assertTrue(res_c["is_correct"])

    def test_03_numerical_rejects_273_15_and_handles_missing_unit(self):
        spec = detect_numerical_spec(FREEZING_Q_TEXT, 2.0)
        self.assertIsNotNone(spec)

        # Pure water freezing point (273.15 K) MUST NOT be marked correct!
        res_wrong = evaluate_numerical_answer(101, spec, "Final answer: 273.15 K")
        self.assertEqual(res_wrong["awarded_marks"], 0.0)
        self.assertFalse(res_wrong["is_correct"])
        self.assertTrue(any("PURE water" in c for c in res_wrong["incorrect_concepts"]))

        # Correct magnitude missing unit -> explicit unit deduction & explanation
        res_no_unit = evaluate_numerical_answer(101, spec, "Tf = 270.67")
        self.assertLess(res_no_unit["awarded_marks"], 2.0)
        self.assertTrue(any("Missing unit" in c for c in res_no_unit["incorrect_concepts"]))

    def test_04_numerical_partial_calculations_and_missing_answer(self):
        spec = detect_numerical_spec(FREEZING_Q_TEXT, 3.0)
        # Student wrote correct formula, molality, and ΔTf, but stopped without subtracting from 273.15
        partial = "ΔTf = Kf × m; m = 1.33 mol/kg; ΔTf = 2.48 K"
        res_p = evaluate_numerical_answer(101, spec, partial)
        self.assertGreater(res_p["awarded_marks"], 0.0)
        self.assertLess(res_p["awarded_marks"], 3.0)
        self.assertFalse(res_p["is_correct"])

        # Empty answer -> 0 marks, all steps listed missing
        res_empty = evaluate_numerical_answer(101, spec, "")
        self.assertEqual(res_empty["awarded_marks"], 0.0)
        self.assertEqual(len(res_empty["missing_points"]), len(spec.steps))

    def test_05_missing_marking_scheme_with_and_without_gemini(self):
        q = Question(
            id=999,
            question_text="Explain why transition metals form coloured ions.",
            question_type="descriptive",
            marks=2,
            has_diagram_or_equation=False,
            is_demo=False,
        )
        q.marking_scheme = None

        # Without Gemini key -> honest pending_manual_review (never fakes AI score!)
        with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(settings, "GEMINI_API_KEY", ""):
            res_unconf = evaluate_descriptive(q, "Because of d-d transitions.")
            self.assertTrue(res_unconf["needs_manual_review"])
            self.assertEqual(res_unconf["evaluation_method"], "pending_manual_review")
            self.assertNotEqual(res_unconf["provider_used"], "gemini")

        # With mocked Gemini -> clearly labeled AI-assisted (NOT official CBSE rubric) & capped confidence
        mock_body = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": json.dumps(
                                    {
                                        "expected_answer": "Presence of unpaired d-electrons allows d-d transitions absorbing visible light.",
                                        "awarded_marks": 2.0,
                                        "point_results": [
                                            {"description": "Unpaired d-electrons", "max_marks": 1.0, "awarded_marks": 1.0, "achieved": True, "feedback": "Mentioned."},
                                            {"description": "d-d transition in visible region", "max_marks": 1.0, "awarded_marks": 1.0, "achieved": True, "feedback": "Accurate."},
                                        ],
                                        "correct_points_identified": ["Unpaired d-electrons", "d-d transition"],
                                        "missing_points": [],
                                        "incorrect_concepts": [],
                                        "explanation": "Both core concepts present.",
                                        "confidence": 0.99,  # intentionally high to test capping at 0.85!
                                    }
                                )
                            }
                        ]
                    }
                }
            ]
        }
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = mock_body

        with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
            settings, "GEMINI_API_KEY", "AIzaFakeKeyForUnitTest12345"
        ), patch("app.ai.llm_provider.httpx.post", return_value=mock_resp):
            res_ai = evaluate_without_official_rubric_with_ai(q, "Unpaired d electrons undergo d-d transition.")
            self.assertTrue(res_ai["ok"])
            self.assertEqual(res_ai["evaluation_source"], "ai_assisted_no_official_rubric")
            self.assertLessEqual(res_ai["confidence"], 0.85)
            self.assertEqual(res_ai["provider_used"], "gemini")

    def test_06_gemini_api_failure_and_connectivity_check(self):
        with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
            settings, "GEMINI_API_KEY", "AIzaFakeKeyForUnitTest12345"
        ):
            # 429 rate limit
            with patch("app.ai.llm_provider.httpx.post", return_value=MagicMock(status_code=429)):
                conn = verify_ai_connectivity()
                self.assertFalse(conn["ok"])
                self.assertEqual(conn["status"], "rate_limited")
                self.assertNotIn("AIzaFakeKeyForUnitTest12345", str(conn))

            # Network timeout
            with patch("app.ai.llm_provider.httpx.post", side_effect=httpx.ReadTimeout("timeout")):
                q = Question(
                    id=1000,
                    question_text="Define Kohlrausch's law.",
                    question_type="short",
                    marks=2,
                    has_diagram_or_equation=False,
                    is_demo=False,
                )
                q.marking_scheme = None
                res = evaluate_descriptive(q, "Limiting molar conductivity equals sum of ion contributions.")
                self.assertTrue(res["needs_manual_review"])
                self.assertEqual(res["ai_status"], "timeout")
                self.assertEqual(res["provider_used"], "deterministic_fallback")


if __name__ == "__main__":
    unittest.main(verbosity=2)
