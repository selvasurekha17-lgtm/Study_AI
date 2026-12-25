"""End-to-end backend test suite covering Auth, RBAC, Test Generation, Anti-Repetition,
Strict Rubric Evaluation, Handwritten Upload Validation, and Game Timer/Cooldown.

Runs with standard library `unittest` (and also works with pytest if installed).
"""

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Point tests at an isolated temporary SQLite database
_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name, 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMPDIR.name, "uploads"))
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["LLM_PROVIDER"] = "none"
os.environ["OCR_ENGINE"] = "none"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.ai.evaluator import evaluate_descriptive  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models.question import Question  # noqa: E402
from sqlalchemy.orm import joinedload  # noqa: E402
from app.models.question import MarkingScheme  # noqa: E402


class TestAIExamPrepBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_ctx = TestClient(app)
        cls.client = cls.client_ctx.__enter__()

        # Login demo student and admin
        r_s = cls.client.post(
            "/api/v1/auth/login",
            json={"email": settings.DEMO_STUDENT_EMAIL, "password": settings.DEMO_STUDENT_PASSWORD},
        )
        assert r_s.status_code == 200, r_s.text
        cls.student_token = r_s.json()["access_token"]
        cls.student_headers = {"Authorization": f"Bearer {cls.student_token}"}

        r_a = cls.client.post(
            "/api/v1/auth/login",
            json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
        )
        assert r_a.status_code == 200, r_a.text
        cls.admin_token = r_a.json()["access_token"]
        cls.admin_headers = {"Authorization": f"Bearer {cls.admin_token}"}

    @classmethod
    def tearDownClass(cls):
        cls.client_ctx.__exit__(None, None, None)

    def test_01_health_and_subjects_strictly_class_12(self):
        h = self.client.get("/api/v1/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["status"], "ok")

        res = self.client.get("/api/v1/subjects", headers=self.student_headers)
        self.assertEqual(res.status_code, 200)
        names = [s["name"] for s in res.json()]
        self.assertEqual(len(names), 6)
        self.assertIn("Chemistry", names)
        self.assertNotIn("Organic Chemistry", names)
        for s in res.json():
            self.assertEqual(s["class_level"], 12)

    def test_02_registration_duplicate_and_rbac(self):
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Test Student",
                "email": "newstudent@example.edu",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertEqual(reg.status_code, 201)
        self.assertEqual(reg.json()["user"]["role"], "student")

        # Duplicate email rejected
        dup = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Test Student 2",
                "email": "newstudent@example.edu",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Student forbidden from admin endpoints
        forb = self.client.get("/api/v1/admin/overview", headers=self.student_headers)
        self.assertEqual(forb.status_code, 403)

        # Admin allowed
        ok = self.client.get("/api/v1/admin/overview", headers=self.admin_headers)
        self.assertEqual(ok.status_code, 200)
        self.assertGreaterEqual(ok.json()["approved_questions"], 20)

    def test_03_strict_rubric_electrochemical_cell_example(self):
        """Matches the exact prompt requirement: partial answer MUST score 1/3, NOT 3/3."""
        db = SessionLocal()
        try:
            q = (
                db.query(Question)
                .options(joinedload(Question.marking_scheme).joinedload(MarkingScheme.points))
                .filter(Question.question_text.like("%working principle of an electrochemical cell%"))
                .first()
            )
            self.assertIsNotNone(q)

            partial_answer = (
                "Chemical energy is converted into electrical energy through oxidation and reduction reactions."
            )
            res = evaluate_descriptive(q, partial_answer)
            self.assertEqual(res["max_marks"], 3.0)
            self.assertEqual(res["awarded_marks"], 1.0, f"Expected strictly 1/3, got {res}")

            full_answer = (
                "Chemical energy is converted into electrical energy. "
                "Oxidation occurs at the anode and reduction occurs at the cathode."
            )
            res_full = evaluate_descriptive(q, full_answer)
            self.assertEqual(res_full["awarded_marks"], 3.0, f"Expected 3/3, got {res_full}")

            wrong_answer = "Oxidation occurs at the cathode and reduction occurs at the anode."
            res_wrong = evaluate_descriptive(q, wrong_answer)
            self.assertLessEqual(res_wrong["awarded_marks"], 0.0)
        finally:
            db.close()

    def test_04_test_generation_autosave_submit_and_anti_repetition(self):
        subjects = self.client.get("/api/v1/subjects", headers=self.student_headers).json()
        chem = next(s for s in subjects if s["name"] == "Chemistry")
        eng = next(s for s in subjects if s["name"] == "English")

        # Fresh test requesting fewer than 5 or exceeding unique count MUST now succeed with exact count
        eng_5 = self.client.post(
            "/api/v1/tests/generate",
            headers=self.student_headers,
            json={"subject_id": eng["id"], "attempt_mode": "fresh", "num_questions": 5},
        )
        self.assertEqual(eng_5.status_code, 200, eng_5.text)
        eng_session = self.client.get(f"/api/v1/tests/{eng_5.json()['id']}", headers=self.student_headers).json()
        self.assertEqual(len(eng_session["questions"]), 5)
        for q in eng_session["questions"]:
            self.assertTrue(q["is_demo"])

        gen = self.client.post(
            "/api/v1/tests/generate",
            headers=self.student_headers,
            json={
                "subject_id": chem["id"],
                "selection_mode": "full_syllabus",
                "attempt_mode": "fresh",
                "num_questions": 5,
                "is_timed": True,
            },
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        test_id = gen.json()["id"]

        session = self.client.get(f"/api/v1/tests/{test_id}", headers=self.student_headers).json()
        self.assertEqual(len(session["questions"]), 5)
        # Ensure answers/is_correct are never leaked during exam
        for q in session["questions"]:
            for opt in q["options"]:
                self.assertNotIn("is_correct", opt)

        # Autosave answers
        first_q = session["questions"][0]
        save = self.client.put(
            f"/api/v1/tests/{test_id}/answers",
            headers=self.student_headers,
            json={
                "question_id": first_q["id"],
                "answer_mode": "mcq" if first_q["question_type"] == "mcq" else "typed",
                "selected_option_label": "A" if first_q["question_type"] == "mcq" else None,
                "typed_answer": "Sample draft answer" if first_q["question_type"] != "mcq" else None,
            },
        )
        self.assertEqual(save.status_code, 200)

        # Reject invalid magic-byte upload (.png extension with text content)
        bad_upload = self.client.post(
            f"/api/v1/tests/{test_id}/questions/{first_q['id']}/upload-handwritten",
            headers=self.student_headers,
            files={"file": ("fake.png", io.BytesIO(b"not a real png file"), "image/png")},
        )
        self.assertEqual(bad_upload.status_code, 400)

        # Submit test
        sub = self.client.post(
            f"/api/v1/tests/{test_id}/submit",
            headers=self.student_headers,
            json={"time_taken_seconds": 120},
        )
        self.assertEqual(sub.status_code, 200, sub.text)
        self.assertIn("motivational_tier", sub.json())

        # Fetch full results
        res = self.client.get(f"/api/v1/tests/{test_id}/results", headers=self.student_headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["questions"]), 5)

        # Check analytics and recommendations updated from real DB data
        dash = self.client.get("/api/v1/analytics/dashboard", headers=self.student_headers)
        self.assertEqual(dash.status_code, 200)
        self.assertGreaterEqual(dash.json()["total_tests_attended"], 1)

        # Fresh test exceeding unique question count MUST return EXACT requested count (repetition allowed!)
        repeat_fresh = self.client.post(
            "/api/v1/tests/generate",
            headers=self.student_headers,
            json={
                "subject_id": chem["id"],
                "attempt_mode": "fresh",
                "num_questions": 25,
            },
        )
        self.assertEqual(repeat_fresh.status_code, 200, repeat_fresh.text)
        rep_sess = self.client.get(f"/api/v1/tests/{repeat_fresh.json()['id']}", headers=self.student_headers).json()
        self.assertEqual(len(rep_sess["questions"]), 25)

        # Revision test of 5 questions on Chemistry SHOULD succeed (allows previously attempted)
        rev = self.client.post(
            "/api/v1/tests/generate",
            headers=self.student_headers,
            json={
                "subject_id": chem["id"],
                "attempt_mode": "revision",
                "num_questions": 5,
            },
        )
        self.assertEqual(rev.status_code, 200, rev.text)

    def test_05_game_session_and_server_side_cooldown(self):
        subjects = self.client.get("/api/v1/subjects", headers=self.student_headers).json()
        phys = next(s for s in subjects if s["name"] == "Physics")

        start = self.client.post(
            "/api/v1/games/start",
            headers=self.student_headers,
            json={"subject_id": phys["id"]},
        )
        self.assertEqual(start.status_code, 200, start.text)
        gdata = start.json()
        self.assertEqual(gdata["game_name"], "Equation Race")
        self.assertGreater(gdata["remaining_seconds"], 200)

        ans = self.client.post(
            f"/api/v1/games/{gdata['session_id']}/answer",
            headers=self.student_headers,
            json={
                "item_id": gdata["current_item"]["id"],
                "answer": gdata["current_item"]["options"][0],
            },
        )
        self.assertEqual(ans.status_code, 200)

        fin = self.client.post(
            f"/api/v1/games/{gdata['session_id']}/finish",
            headers=self.student_headers,
        )
        self.assertEqual(fin.status_code, 200)
        self.assertIsNotNone(fin.json()["cooldown_until"])

        # Attempting to start again immediately MUST be locked with 429
        locked = self.client.post(
            "/api/v1/games/start",
            headers=self.student_headers,
            json={"subject_id": phys["id"]},
        )
        self.assertEqual(locked.status_code, 429)


if __name__ == "__main__":
    unittest.main(verbosity=2)
