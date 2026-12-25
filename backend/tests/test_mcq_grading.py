"""Mandatory automated test suite for deterministic MCQ grading & submission pipeline.

Covers ALL 7 required scenarios:
1. All 5 MCQs answered correctly -> 5/5 (correct=5, incorrect=0).
2. All 5 answered incorrectly -> 0/5 (correct=0, incorrect=5).
3. 3 correct and 2 incorrect -> 3/5 (correct=3, incorrect=2).
4. Some questions unanswered -> accurate unanswered_mcq_count (not counted as wrong).
5. Answers submitted in a different option order (canonical option ID match).
6. Repeated question instances with different selected answers -> independent marks.
7. Submission after navigating between questions (atomic submit payload flush).
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'mcq_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import joinedload  # noqa: E402

from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.curriculum import Subject  # noqa: E402
from app.models.question import Question  # noqa: E402


class TestMCQGradingPipeline(unittest.TestCase):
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
            cls.phys = db.query(Subject).filter(Subject.name == "Physics").first()
            cls.chem = db.query(Subject).filter(Subject.name == "Chemistry").first()
            # Map question_id -> (correct_option_id, correct_label, wrong_option_id, wrong_label)
            cls.key_map = {}
            for q in db.query(Question).options(joinedload(Question.options)).filter(Question.question_type == "mcq").all():
                cor = next((o for o in q.options if o.is_correct), None)
                wrn = next((o for o in q.options if not o.is_correct), None)
                if cor and wrn:
                    cls.key_map[q.id] = {
                        "cor_id": cor.id,
                        "cor_lbl": cor.option_label,
                        "cor_txt": cor.option_text,
                        "wrn_id": wrn.id,
                        "wrn_lbl": wrn.option_label,
                        "wrn_txt": wrn.option_text,
                    }
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def _create_mcq_test(self, subject_id: int, num_questions: int = 5):
        g = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={
                "subject_id": subject_id,
                "selection_mode": "custom",
                "question_types": ["mcq"],
                "marks_filter": [1],
                "attempt_mode": "fresh",
                "num_questions": num_questions,
            },
        )
        self.assertEqual(g.status_code, 200, g.text)
        tid = g.json()["id"]
        sess = self.client.get(f"/api/v1/tests/{tid}", headers=self.headers).json()
        return tid, sess["questions"]

    def test_01_all_five_correct_awards_full_marks(self):
        tid, qs = self._create_mcq_test(self.phys.id, 5)
        for q in qs:
            k = self.key_map[q["id"]]
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={
                    "question_id": q["id"],
                    "test_question_id": q["test_question_id"],
                    "answer_mode": "mcq",
                    "selected_option_id": k["cor_id"],
                    "selected_option_label": k["cor_lbl"],
                },
            )
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 60})
        self.assertEqual(sub.status_code, 200, sub.text)
        body = sub.json()
        self.assertEqual(body["obtained_marks"], 5.0)
        self.assertEqual(body["total_marks"], 5.0)
        self.assertEqual(body["correct_mcq_count"], 5)
        self.assertEqual(body["incorrect_mcq_count"], 0)
        self.assertEqual(body["unanswered_mcq_count"], 0)

    def test_02_all_five_wrong_awards_zero_marks(self):
        tid, qs = self._create_mcq_test(self.phys.id, 5)
        for q in qs:
            k = self.key_map[q["id"]]
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={
                    "question_id": q["id"],
                    "test_question_id": q["test_question_id"],
                    "answer_mode": "mcq",
                    "selected_option_id": k["wrn_id"],
                    "selected_option_label": k["wrn_lbl"],
                },
            )
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 60})
        body = sub.json()
        self.assertEqual(body["obtained_marks"], 0.0)
        self.assertEqual(body["correct_mcq_count"], 0)
        self.assertEqual(body["incorrect_mcq_count"], 5)

    def test_03_three_correct_two_incorrect_awards_three_out_of_five(self):
        tid, qs = self._create_mcq_test(self.chem.id, 5)
        for idx, q in enumerate(qs):
            k = self.key_map[q["id"]]
            pick_correct = idx < 3
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={
                    "question_id": q["id"],
                    "test_question_id": q["test_question_id"],
                    "answer_mode": "mcq",
                    "selected_option_id": k["cor_id"] if pick_correct else k["wrn_id"],
                },
            )
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 90})
        body = sub.json()
        self.assertEqual(body["obtained_marks"], 3.0)
        self.assertEqual(body["total_marks"], 5.0)
        self.assertEqual(body["correct_mcq_count"], 3)
        self.assertEqual(body["incorrect_mcq_count"], 2)

    def test_04_some_questions_unanswered_counted_accurately(self):
        tid, qs = self._create_mcq_test(self.phys.id, 5)
        # Answer only Q0 (correct) and Q1 (wrong); leave Q2, Q3, Q4 unanswered!
        k0 = self.key_map[qs[0]["id"]]
        k1 = self.key_map[qs[1]["id"]]
        self.client.put(
            f"/api/v1/tests/{tid}/answers",
            headers=self.headers,
            json={"question_id": qs[0]["id"], "test_question_id": qs[0]["test_question_id"], "answer_mode": "mcq", "selected_option_id": k0["cor_id"]},
        )
        self.client.put(
            f"/api/v1/tests/{tid}/answers",
            headers=self.headers,
            json={"question_id": qs[1]["id"], "test_question_id": qs[1]["test_question_id"], "answer_mode": "mcq", "selected_option_id": k1["wrn_id"]},
        )
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 45})
        body = sub.json()
        self.assertEqual(body["obtained_marks"], 1.0)
        self.assertEqual(body["correct_mcq_count"], 1)
        self.assertEqual(body["incorrect_mcq_count"], 1)
        self.assertEqual(body["unanswered_mcq_count"], 3)

        res = self.client.get(f"/api/v1/tests/{tid}/results", headers=self.headers).json()
        self.assertEqual(res["unanswered_mcq_count"], 3)
        self.assertEqual(res["incorrect_mcq_count"], 1)

    def test_05_canonical_option_id_independent_of_display_order_or_label(self):
        tid, qs = self._create_mcq_test(self.phys.id, 5)
        # Intentionally pass a WRONG display label alongside the CORRECT canonical option ID!
        for q in qs:
            k = self.key_map[q["id"]]
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={
                    "question_id": q["id"],
                    "test_question_id": q["test_question_id"],
                    "answer_mode": "mcq",
                    "selected_option_id": k["cor_id"],
                    "selected_option_label": k["wrn_lbl"],  # intentionally mismatched display label!
                },
            )
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 50})
        self.assertEqual(sub.json()["obtained_marks"], 5.0)
        self.assertEqual(sub.json()["correct_mcq_count"], 5)

    def test_06_repeated_instances_different_answers_graded_independently(self):
        # Chemistry has fewer than 6 unique 1-mark MCQs, so requesting 6 forces repetition!
        tid, qs = self._create_mcq_test(self.chem.id, 6)
        by_qid = {}
        for q in qs:
            by_qid.setdefault(q["id"], []).append(q)
        dup_pair = next(v for v in by_qid.values() if len(v) >= 2)
        inst_correct, inst_wrong = dup_pair[0], dup_pair[1]
        k = self.key_map[inst_correct["id"]]

        # Answer 1st instance correctly, 2nd instance wrongly
        self.client.put(
            f"/api/v1/tests/{tid}/answers",
            headers=self.headers,
            json={"question_id": inst_correct["id"], "test_question_id": inst_correct["test_question_id"], "answer_mode": "mcq", "selected_option_id": k["cor_id"]},
        )
        self.client.put(
            f"/api/v1/tests/{tid}/answers",
            headers=self.headers,
            json={"question_id": inst_wrong["id"], "test_question_id": inst_wrong["test_question_id"], "answer_mode": "mcq", "selected_option_id": k["wrn_id"]},
        )

        self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 70})
        res = self.client.get(f"/api/v1/tests/{tid}/results", headers=self.headers).json()
        r_cor = next(r for r in res["questions"] if r["test_question_id"] == inst_correct["test_question_id"])
        r_wrn = next(r for r in res["questions"] if r["test_question_id"] == inst_wrong["test_question_id"])
        self.assertEqual(r_cor["awarded_marks"], 1.0)
        self.assertTrue(r_cor["is_correct"])
        self.assertEqual(r_wrn["awarded_marks"], 0.0)
        self.assertFalse(r_wrn["is_correct"])

    def test_07_atomic_submit_payload_preserves_answers_after_navigation(self):
        tid, qs = self._create_mcq_test(self.phys.id, 5)
        # Simulate navigating quickly across all 5 questions and submitting all answers atomically on /submit
        answers_batch = []
        for idx, q in enumerate(reversed(qs)):  # reversed navigation order
            k = self.key_map[q["id"]]
            answers_batch.append(
                {
                    "question_id": q["id"],
                    "test_question_id": q["test_question_id"],
                    "answer_mode": "mcq",
                    "selected_option_id": k["cor_id"] if idx < 4 else k["wrn_id"],
                }
            )
        sub = self.client.post(
            f"/api/v1/tests/{tid}/submit",
            headers=self.headers,
            json={"time_taken_seconds": 80, "answers": answers_batch},
        )
        self.assertEqual(sub.status_code, 200, sub.text)
        body = sub.json()
        self.assertEqual(body["obtained_marks"], 4.0)
        self.assertEqual(body["correct_mcq_count"], 4)
        self.assertEqual(body["incorrect_mcq_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
