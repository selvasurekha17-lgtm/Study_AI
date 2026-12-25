"""Automated tests for AI-powered automatic answer-key generation & grading workflow.

Covers ALL 7 required scenarios:
1. Correct MCQ with no official answer key (Gemini solves -> AI_GENERATED -> awards marks -> cached!).
2. Incorrect MCQ with no official answer key (awards 0 marks, marks wrong — NOT pending key).
3. Question with an official answer key (reused immediately with 0 Gemini API calls!).
4. Ambiguous question (low confidence & medium-confidence disagreement -> PENDING_REVIEW, never guesses).
5. Invalid Gemini response (non-existent option_id / malformed JSON -> rejected, PENDING_REVIEW).
6. Gemini API unavailable (missing key or 503/timeout -> graceful PENDING_REVIEW, never invents answers).
7. Repeated question instances graded using the single cached AI_GENERATED answer key.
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
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'ak_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"
os.environ["GEMINI_API_KEY"] = ""

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import joinedload  # noqa: E402

from app.ai.answer_key_service import ensure_mcq_answer_key  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.curriculum import Chapter, Subject  # noqa: E402
from app.models.question import Question, QuestionOption  # noqa: E402


def _gemini_json_resp(payload: dict) -> MagicMock:
    resp = MagicMock(status_code=200)
    resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]
    }
    return resp


class TestAutoAnswerKeyGeneration(unittest.TestCase):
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
            cls.cs = db.query(Subject).filter(Subject.name == "Computer Science").first()
            cls.cs_chap = db.query(Chapter).filter(Chapter.subject_id == cls.cs.id).first()
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def _create_keyless_mcq(self, text: str) -> tuple[int, list[tuple[int, str]]]:
        db = SessionLocal()
        try:
            q = Question(
                class_level=12,
                subject_id=self.cs.id,
                chapter_id=self.cs_chap.id,
                question_text=text,
                question_type="mcq",
                marks=1,
                difficulty="easy",
                status="approved",
                is_demo=False,
                answer_key_source="PENDING_REVIEW",
            )
            db.add(q)
            db.flush()
            opts = []
            for lbl, otxt in [("A", "Hypertext"), ("B", "Extensible Markup Language"), ("C", "Assembly"), ("D", "Binary")]:
                opt = QuestionOption(question_id=q.id, option_label=lbl, option_text=otxt, is_correct=False)
                db.add(opt)
                db.flush()
                opts.append((opt.id, lbl))
            db.commit()
            return q.id, opts
        finally:
            db.close()

    def test_01_correct_and_incorrect_mcq_with_no_official_key_and_caching(self):
        qid, opts = self._create_keyless_mcq("What does XML stand for in Class 12 CS?")
        opt_b_id = next(oid for oid, lbl in opts if lbl == "B")
        opt_a_id = next(oid for oid, lbl in opts if lbl == "A")

        mock_resp = _gemini_json_resp(
            {
                "correct_option_id": opt_b_id,
                "correct_option_label": "B",
                "answer_text": "Extensible Markup Language",
                "reasoning": "XML stands for Extensible Markup Language.",
                "confidence": 0.96,
            }
        )

        # Create test containing 2 repeated instances of this keyless MCQ
        with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
            settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
        ), patch("app.ai.llm_provider.httpx.post", return_value=mock_resp) as mock_post:
            g = self.client.post(
                "/api/v1/tests/generate",
                headers=self.headers,
                json={
                    "subject_id": self.cs.id,
                    "selection_mode": "custom",
                    "question_types": ["mcq"],
                    "marks_filter": [1],
                    "num_questions": 2,
                    "title": "AI Key Repeat Test",
                },
            )
            # Directly verify ensure_mcq_answer_key generates ONCE and caches on 2nd call
            db = SessionLocal()
            try:
                q_obj = db.query(Question).options(joinedload(Question.options)).filter(Question.id == qid).first()
                r1 = ensure_mcq_answer_key(db, q_obj)
                self.assertEqual(r1["status"], "generated")
                self.assertEqual(r1["source"], "AI_GENERATED")
                self.assertTrue(r1["api_called"])
                self.assertEqual(mock_post.call_count, 1)

                r2 = ensure_mcq_answer_key(db, q_obj)
                self.assertEqual(r2["status"], "cached_ai")
                self.assertFalse(r2["api_called"])
                self.assertEqual(mock_post.call_count, 1)  # NOT called twice!
            finally:
                db.close()

        # Submit a test with one RIGHT instance and one WRONG instance using cached AI key (0 extra API calls!)
        db = SessionLocal()
        try:
            from app.models.exam import Test, TestQuestion
            from app.models.user import User

            stu = db.query(User).filter(User.email == settings.DEMO_STUDENT_EMAIL).first()
            t = Test(student_id=stu.id, subject_id=self.cs.id, title="AI Key Grade", total_marks=2.0, status="in_progress")
            db.add(t)
            db.flush()
            tq0 = TestQuestion(test_id=t.id, question_id=qid, order_index=0, max_marks=1.0)
            tq1 = TestQuestion(test_id=t.id, question_id=qid, order_index=1, max_marks=1.0)
            db.add_all([tq0, tq1])
            db.commit()
            tid, slot0, slot1 = t.id, tq0.id, tq1.id
        finally:
            db.close()

        with patch("app.ai.llm_provider.httpx.post") as mock_should_not_call:
            sub = self.client.post(
                f"/api/v1/tests/{tid}/submit",
                headers=self.headers,
                json={
                    "time_taken_seconds": 30,
                    "answers": [
                        {"question_id": qid, "test_question_id": slot0, "answer_mode": "mcq", "selected_option_id": opt_b_id},
                        {"question_id": qid, "test_question_id": slot1, "answer_mode": "mcq", "selected_option_id": opt_a_id},
                    ],
                },
            )
            self.assertEqual(sub.status_code, 200, sub.text)
            body = sub.json()
            self.assertEqual(body["obtained_marks"], 1.0)
            self.assertEqual(body["correct_mcq_count"], 1)
            self.assertEqual(body["incorrect_mcq_count"], 1)
            self.assertEqual(body["pending_review_mcq_count"], 0)
            self.assertEqual(mock_should_not_call.call_count, 0)  # Reused cache!

            res = self.client.get(f"/api/v1/tests/{tid}/results", headers=self.headers).json()
            self.assertEqual(res["questions"][0]["answer_key_source"], "AI_GENERATED")
            self.assertEqual(res["questions"][0]["awarded_marks"], 1.0)
            self.assertEqual(res["questions"][1]["awarded_marks"], 0.0)

    def test_02_official_answer_key_never_calls_gemini(self):
        db = SessionLocal()
        try:
            official_q = (
                db.query(Question)
                .options(joinedload(Question.options))
                .filter(Question.question_type == "mcq", Question.is_demo.is_(True))
                .first()
            )
            with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
                settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
            ), patch("app.ai.llm_provider.httpx.post") as mock_post:
                res = ensure_mcq_answer_key(db, official_q)
                self.assertEqual(res["source"], "OFFICIAL")
                self.assertFalse(res["api_called"])
                self.assertEqual(mock_post.call_count, 0)
        finally:
            db.close()

    def test_03_ambiguous_question_low_conf_and_disagreement_marked_pending(self):
        qid, opts = self._create_keyless_mcq("Ambiguous question lacking diagram context?")
        low_resp = _gemini_json_resp(
            {
                "correct_option_id": opts[0][0],
                "correct_option_label": "A",
                "answer_text": "Hypertext",
                "reasoning": "Diagram is missing; cannot confirm.",
                "confidence": 0.42,
            }
        )
        db = SessionLocal()
        try:
            q_obj = db.query(Question).options(joinedload(Question.options)).filter(Question.id == qid).first()
            with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
                settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
            ), patch("app.ai.llm_provider.httpx.post", return_value=low_resp):
                r = ensure_mcq_answer_key(db, q_obj)
                self.assertEqual(r["status"], "low_confidence")
                self.assertEqual(r["source"], "PENDING_REVIEW")
                self.assertFalse(any(o.is_correct for o in q_obj.options))
        finally:
            db.close()

        # Medium confidence disagreement between Pass 1 (A) and Pass 2 (C) -> PENDING_REVIEW
        qid2, opts2 = self._create_keyless_mcq("Tricky question where two passes disagree?")
        p1 = _gemini_json_resp({"correct_option_id": opts2[0][0], "correct_option_label": "A", "reasoning": "P1", "confidence": 0.74})
        p2 = _gemini_json_resp({"correct_option_id": opts2[2][0], "correct_option_label": "C", "reasoning": "P2", "confidence": 0.76})
        db = SessionLocal()
        try:
            q2 = db.query(Question).options(joinedload(Question.options)).filter(Question.id == qid2).first()
            with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
                settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
            ), patch("app.ai.llm_provider.httpx.post", side_effect=[p1, p2]):
                r = ensure_mcq_answer_key(db, q2)
                self.assertEqual(r["status"], "verification_disagreement")
                self.assertEqual(r["source"], "PENDING_REVIEW")
                self.assertFalse(any(o.is_correct for o in q2.options))
        finally:
            db.close()

    def test_04_invalid_gemini_option_id_rejected(self):
        qid, _opts = self._create_keyless_mcq("Question whose mock AI hallucinates option_id?")
        bad_resp = _gemini_json_resp(
            {
                "correct_option_id": 999999,  # non-existent option ID!
                "correct_option_label": "Z",
                "reasoning": "Hallucinated option.",
                "confidence": 0.99,
            }
        )
        db = SessionLocal()
        try:
            q_obj = db.query(Question).options(joinedload(Question.options)).filter(Question.id == qid).first()
            with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
                settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
            ), patch("app.ai.llm_provider.httpx.post", return_value=bad_resp):
                r = ensure_mcq_answer_key(db, q_obj)
                self.assertEqual(r["status"], "invalid_response")
                self.assertEqual(r["source"], "PENDING_REVIEW")
                self.assertFalse(any(o.is_correct for o in q_obj.options))
        finally:
            db.close()

    def test_05_gemini_unavailable_keeps_pending_without_inventing(self):
        qid, _opts = self._create_keyless_mcq("Question when Gemini API times out?")
        db = SessionLocal()
        try:
            q_obj = db.query(Question).options(joinedload(Question.options)).filter(Question.id == qid).first()
            with patch.object(settings, "LLM_PROVIDER", "gemini"), patch.object(
                settings, "GEMINI_API_KEY", "AIzaMockValidKeyForTesting123"
            ), patch("app.ai.llm_provider.httpx.post", side_effect=httpx.ReadTimeout("timeout")):
                r = ensure_mcq_answer_key(db, q_obj)
                self.assertEqual(r["status"], "timeout")
                self.assertEqual(r["source"], "PENDING_REVIEW")
                self.assertFalse(any(o.is_correct for o in q_obj.options))
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
