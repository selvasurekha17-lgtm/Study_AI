"""Automated tests verifying question repetition & independent slots across ALL modes.

Covers:
1. 1 available question, request 5 -> exactly 5 independent instances + separate answers & evaluations.
2. 3 available questions, request 5 -> exactly 5 instances.
3. 1 available question, request 20 -> exactly 20 instances.
4. Previously attempted questions are included in Fresh Test mode.
5. All 5 test modes (full_syllabus, chapter, topic, pyq, custom) support repetition.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'rep_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.curriculum import Chapter, Subject, Topic  # noqa: E402
from app.models.question import Question  # noqa: E402


class TestQuestionRepetitionAllowed(unittest.TestCase):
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
            cls.eng = db.query(Subject).filter(Subject.name == "English").first()
            cls.chem = db.query(Subject).filter(Subject.name == "Chemistry").first()
            # Find an English chapter with exactly 1 question
            cls.eng_single_chap = None
            cls.eng_single_topic = None
            for c in db.query(Chapter).filter(Chapter.subject_id == cls.eng.id).all():
                cnt = db.query(Question).filter(Question.chapter_id == c.id, Question.status == "approved").count()
                if cnt == 1:
                    cls.eng_single_chap = c.id
                    q_obj = db.query(Question).filter(Question.chapter_id == c.id, Question.status == "approved").first()
                    cls.eng_single_topic = q_obj.topic_id
                    break
            assert cls.eng_single_chap is not None
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_01_single_question_request_5_independent_slots_and_eval(self):
        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={
                "subject_id": self.eng.id,
                "selection_mode": "chapter",
                "chapter_id": self.eng_single_chap,
                "attempt_mode": "fresh",
                "num_questions": 5,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        tid = gen.json()["id"]

        sess = self.client.get(f"/api/v1/tests/{tid}", headers=self.headers).json()
        qs = sess["questions"]
        self.assertEqual(len(qs), 5)
        # All 5 instances share the same original question_id, but have UNIQUE test_question_id slots!
        self.assertEqual(len({q["id"] for q in qs}), 1)
        self.assertEqual(len({q["test_question_id"] for q in qs}), 5)
        self.assertTrue(all(q["is_demo"] for q in qs))

        # Save DIFFERENT answers on slot 0 vs slot 1
        q0, q1 = qs[0], qs[1]
        if q0["question_type"] == "mcq":
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={"question_id": q0["id"], "test_question_id": q0["test_question_id"], "answer_mode": "mcq", "selected_option_label": "B"},
            )
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={"question_id": q1["id"], "test_question_id": q1["test_question_id"], "answer_mode": "mcq", "selected_option_label": "A"},
            )
        else:
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={"question_id": q0["id"], "test_question_id": q0["test_question_id"], "answer_mode": "typed", "typed_answer": "First slot answer"},
            )
            self.client.put(
                f"/api/v1/tests/{tid}/answers",
                headers=self.headers,
                json={"question_id": q1["id"], "test_question_id": q1["test_question_id"], "answer_mode": "typed", "typed_answer": "Second slot answer"},
            )

        # Submit and confirm all 5 instances evaluated independently with distinct saved answers!
        sub = self.client.post(f"/api/v1/tests/{tid}/submit", headers=self.headers, json={"time_taken_seconds": 90})
        self.assertEqual(sub.status_code, 200, sub.text)
        res = self.client.get(f"/api/v1/tests/{tid}/results", headers=self.headers).json()
        self.assertEqual(len(res["questions"]), 5)
        self.assertNotEqual(res["questions"][0]["student_answer"], res["questions"][1]["student_answer"])

    def test_02_three_questions_request_5(self):
        # Chemistry demo bank has exactly 3 three-mark questions.
        db = SessionLocal()
        try:
            chem_3 = (
                db.query(Question)
                .filter(Question.subject_id == self.chem.id, Question.status == "approved", Question.marks == 3)
                .count()
            )
            self.assertEqual(chem_3, 3)
        finally:
            db.close()

        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={
                "subject_id": self.chem.id,
                "selection_mode": "custom",
                "marks_filter": [3],
                "attempt_mode": "fresh",
                "num_questions": 5,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        sess = self.client.get(f"/api/v1/tests/{gen.json()['id']}", headers=self.headers).json()
        self.assertEqual(len(sess["questions"]), 5)
        self.assertEqual(len({q["id"] for q in sess["questions"]}), 3)
        self.assertEqual(len({q["test_question_id"] for q in sess["questions"]}), 5)

    def test_03_single_question_request_20(self):
        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={
                "subject_id": self.eng.id,
                "selection_mode": "chapter",
                "chapter_id": self.eng_single_chap,
                "attempt_mode": "fresh",
                "num_questions": 20,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        sess = self.client.get(f"/api/v1/tests/{gen.json()['id']}", headers=self.headers).json()
        self.assertEqual(len(sess["questions"]), 20)
        self.assertEqual(len({q["test_question_id"] for q in sess["questions"]}), 20)

    def test_04_previously_attempted_included_in_fresh_test(self):
        # test_01 already submitted and recorded the English single-chapter question in QuestionHistory.
        # Generating ANOTHER Fresh test on that exact same chapter MUST succeed!
        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.headers,
            json={
                "subject_id": self.eng.id,
                "selection_mode": "chapter",
                "chapter_id": self.eng_single_chap,
                "attempt_mode": "fresh",
                "num_questions": 5,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        sess = self.client.get(f"/api/v1/tests/{gen.json()['id']}", headers=self.headers).json()
        self.assertEqual(len(sess["questions"]), 5)

    def test_05_all_five_test_modes_support_repetition(self):
        modes = [
            {"selection_mode": "full_syllabus", "num_questions": 10},
            {"selection_mode": "chapter", "chapter_id": self.eng_single_chap, "num_questions": 5},
            {"selection_mode": "topic", "chapter_id": self.eng_single_chap, "topic_id": self.eng_single_topic, "num_questions": 5},
            {"selection_mode": "pyq", "num_questions": 10},
            {"selection_mode": "custom", "chapter_id": self.eng_single_chap, "num_questions": 8},
        ]
        for cfg in modes:
            for attempt_mode in ("fresh", "revision"):
                gen = self.client.post(
                    "/api/v1/tests/generate",
                    headers=self.headers,
                    json={"subject_id": self.eng.id, "attempt_mode": attempt_mode, **cfg},
                )
                self.assertEqual(gen.status_code, 200, f"Failed {cfg} ({attempt_mode}): {gen.text}")
                sess = self.client.get(f"/api/v1/tests/{gen.json()['id']}", headers=self.headers).json()
                self.assertEqual(len(sess["questions"]), cfg["num_questions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
