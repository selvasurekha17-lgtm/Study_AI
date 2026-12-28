"""End-to-end tests for Lottie Buddy1 chatbot, expanded games, Brain Break, versions, and Admin APIs."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'new_features_test.db').as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["ENVIRONMENT"] = "development"
os.environ["GEMINI_API_KEY"] = "test-fake-key-for-unit-tests"
os.environ["GEMINI_MODEL"] = "gemini-2.5-flash"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


class TestNewFeaturesEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()
        cls.admin_token = cls._login(settings.DEMO_ADMIN_EMAIL, settings.DEMO_ADMIN_PASSWORD)
        cls.student_a_token = cls._register_and_login("Priya Verma", "priya.test@example.com", "Pass12345")
        cls.student_b_token = cls._register_and_login("Rohan Nair", "rohan.test@example.com", "Pass12345")

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    @classmethod
    def _login(cls, email: str, password: str) -> str:
        r = cls.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()["access_token"]

    @classmethod
    def _register_and_login(cls, name: str, email: str, password: str) -> str:
        r = cls.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": name,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
        )
        assert r.status_code in (200, 201, 409), r.text
        return cls._login(email, password)

    @staticmethod
    def _hdr(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def test_01_chatbot_meta_uses_authenticated_name_dynamically(self):
        ra = self.client.get("/api/v1/chatbot/meta", headers=self._hdr(self.student_a_token))
        rb = self.client.get("/api/v1/chatbot/meta", headers=self._hdr(self.student_b_token))
        self.assertEqual(ra.status_code, 200)
        self.assertEqual(rb.status_code, 200)
        self.assertEqual(ra.json()["title"], "I'm Lottie Buddy!")
        self.assertIn("Welcome, Priya!", ra.json()["greeting"])
        self.assertIn("Welcome, Rohan!", rb.json()["greeting"])
        self.assertNotIn("Surekha", ra.json()["greeting"])
        self.assertEqual(len(ra.json()["subjects"]), 6)

    def test_02_chatbot_gemini_success_error_and_student_isolation(self):
        fake_ok = MagicMock()
        fake_ok.status_code = 200
        fake_ok.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Ohm's Law states V = I * R at constant temperature."}]}}
            ]
        }

        with (
            patch.object(settings, "GEMINI_API_KEY", "test-fake-key-for-unit-tests"),
            patch.object(settings, "GEMINI_MODEL", "gemini-2.5-flash"),
            patch("app.services.chatbot_service.httpx.post", return_value=fake_ok),
        ):
            r1 = self.client.post(
                "/api/v1/chatbot/message",
                headers=self._hdr(self.student_a_token),
                json={"message": "Explain Ohm's Law", "subject_name": "Physics"},
            )
        self.assertEqual(r1.status_code, 200, r1.text)
        conv_id = r1.json()["conversation_id"]
        self.assertIn("Ohm's Law", r1.json()["assistant_message"]["content"])

        # Student B MUST NOT access Student A's conversation
        r_forbid = self.client.get(
            f"/api/v1/chatbot/conversations/{conv_id}",
            headers=self._hdr(self.student_b_token),
        )
        self.assertEqual(r_forbid.status_code, 404)

        r_del_forbid = self.client.delete(
            f"/api/v1/chatbot/conversations/{conv_id}",
            headers=self._hdr(self.student_b_token),
        )
        self.assertEqual(r_del_forbid.status_code, 404)

        # Gemini 429 error MUST return real HTTP 429 (never fake reply)
        fake_429 = MagicMock()
        fake_429.status_code = 429
        fake_429.text = "Quota exceeded"
        with (
            patch.object(settings, "GEMINI_API_KEY", "test-fake-key-for-unit-tests"),
            patch.object(settings, "GEMINI_MODEL", "gemini-2.5-flash"),
            patch("app.services.chatbot_service.httpx.post", return_value=fake_429),
        ):
            r_err = self.client.post(
                "/api/v1/chatbot/message",
                headers=self._hdr(self.student_a_token),
                json={"message": "Follow up question", "conversation_id": conv_id},
            )
        self.assertEqual(r_err.status_code, 429)
        self.assertEqual(r_err.json()["detail"]["error_code"], "rate_limited")

    def test_03_expanded_subject_games_have_large_unique_pool_and_no_repeats(self):
        hub = self.client.get("/api/v1/games/hub", headers=self._hdr(self.student_a_token))
        self.assertEqual(hub.status_code, 200)
        games = hub.json()["games"]
        self.assertEqual(len(games), 6)
        for g in games:
            self.assertGreaterEqual(
                g["available_items"],
                20,
                f"Expected 20+ items for {g['subject_name']}, got {g['available_items']}",
            )

        # Play 10 questions in a row in Physics and confirm zero duplicates within session
        phys = next(g for g in games if g["subject_name"] == "Physics")
        start = self.client.post(
            "/api/v1/games/start",
            headers=self._hdr(self.student_a_token),
            json={"subject_id": phys["subject_id"], "difficulty": 1},
        )
        self.assertEqual(start.status_code, 200, start.text)
        sess_id = start.json()["session_id"]
        seen_ids = set()
        curr = start.json()["current_item"]
        for _ in range(10):
            self.assertNotIn(curr["id"], seen_ids, "Duplicate question served inside same session!")
            seen_ids.add(curr["id"])
            ans = self.client.post(
                f"/api/v1/games/{sess_id}/answer",
                headers=self._hdr(self.student_a_token),
                json={"item_id": curr["id"], "answer": curr["options"][0]},
            )
            self.assertEqual(ans.status_code, 200)
            curr = ans.json()["next_item"]

        fin = self.client.post(
            f"/api/v1/games/{sess_id}/finish",
            headers=self._hdr(self.student_a_token),
        )
        self.assertEqual(fin.status_code, 200)

        # Server-side 1-hour cooldown enforced
        blocked = self.client.post(
            "/api/v1/games/start",
            headers=self._hdr(self.student_a_token),
            json={"subject_id": phys["subject_id"], "difficulty": 1},
        )
        self.assertEqual(blocked.status_code, 429)

    def test_04_brain_break_fun_zone_independent_and_persisted(self):
        hub = self.client.get("/api/v1/games/brain-break/hub", headers=self._hdr(self.student_a_token))
        self.assertEqual(hub.status_code, 200)
        self.assertGreaterEqual(hub.json()["total_items"], 40)

        start = self.client.post(
            "/api/v1/games/brain-break/start",
            headers=self._hdr(self.student_a_token),
            json={"difficulty": 0, "target_questions": 5},
        )
        self.assertEqual(start.status_code, 200, start.text)
        sess_id = start.json()["session_id"]
        curr = start.json()["current_item"]
        seen = set()
        for step in range(5):
            self.assertNotIn(curr["id"], seen)
            seen.add(curr["id"])
            r = self.client.post(
                f"/api/v1/games/brain-break/{sess_id}/answer",
                headers=self._hdr(self.student_a_token),
                json={"item_id": curr["id"], "answer": curr["options"][0]},
            )
            self.assertEqual(r.status_code, 200)
            if step < 4:
                curr = r.json()["next_item"]
            else:
                self.assertEqual(r.json()["session_status"], "completed")

    def test_05_versions_and_extended_admin_rbac(self):
        # Public current version works
        pub = self.client.get("/api/v1/versions/current")
        self.assertEqual(pub.status_code, 200)
        self.assertTrue(pub.json()["version_number"])

        # Student MUST get 403 on all admin & version-history endpoints
        protected = [
            "/api/v1/versions/app",
            "/api/v1/versions/lottie-buddy",
            "/api/v1/versions/syllabus",
            "/api/v1/admin/activity",
            "/api/v1/admin/performance-analytics",
            "/api/v1/admin/game-analytics",
            "/api/v1/admin/reviews",
            "/api/v1/admin/chatbot-analytics",
            "/api/v1/admin/system-monitoring",
        ]
        for url in protected:
            r = self.client.get(url, headers=self._hdr(self.student_a_token))
            self.assertEqual(r.status_code, 403, f"Expected 403 for student on {url}, got {r.status_code}")

        # Student submits review -> Admin views and replies
        rev_post = self.client.post(
            "/api/v1/reviews",
            headers=self._hdr(self.student_a_token),
            json={"rating": 5, "category": "chatbot", "comment": "Lottie Buddy is super clear!"},
        )
        self.assertEqual(rev_post.status_code, 201)
        rev_id = rev_post.json()["id"]

        # Duplicate review within 60s must be rejected (409)
        rev_dup = self.client.post(
            "/api/v1/reviews",
            headers=self._hdr(self.student_a_token),
            json={"rating": 5, "category": "chatbot", "comment": "Lottie Buddy is super clear!"},
        )
        self.assertEqual(rev_dup.status_code, 409)

        admin_rev = self.client.get("/api/v1/admin/reviews", headers=self._hdr(self.admin_token))
        self.assertEqual(admin_rev.status_code, 200)
        self.assertGreaterEqual(admin_rev.json()["total_reviews"], 1)

        rep = self.client.patch(
            f"/api/v1/admin/reviews/{rev_id}",
            headers=self._hdr(self.admin_token),
            json={"admin_reply": "Thank you for the feedback!"},
        )
        self.assertEqual(rep.status_code, 200)

        # Admin fetches all monitoring & version histories cleanly
        for url in protected:
            r = self.client.get(url, headers=self._hdr(self.admin_token))
            self.assertEqual(r.status_code, 200, f"Admin failed on {url}: {r.text}")

        # Confirm chatbot analytics recorded real failed request from test_02
        cb = self.client.get("/api/v1/admin/chatbot-analytics", headers=self._hdr(self.admin_token)).json()
        self.assertGreaterEqual(cb["successful_responses"], 1)
        self.assertGreaterEqual(cb["failed_requests"], 1)

        # Confirm lottie buddy asset version does NOT duplicate on repeated read
        v1 = self.client.get("/api/v1/versions/lottie-buddy", headers=self._hdr(self.admin_token)).json()
        v2 = self.client.get("/api/v1/versions/lottie-buddy", headers=self._hdr(self.admin_token)).json()
        self.assertEqual(len(v1["history"]), len(v2["history"]))

        # Confirm no password hashes leaked in admin students/activity
        act_text = self.client.get("/api/v1/admin/activity", headers=self._hdr(self.admin_token)).text
        self.assertNotIn("password_hash", act_text)
        self.assertNotIn("argon2", act_text)

        # Confirm system monitoring includes component versions & syllabus scheduler
        sys_data = self.client.get("/api/v1/admin/system-monitoring", headers=self._hdr(self.admin_token)).json()
        self.assertIn("component_versions", sys_data)
        self.assertGreaterEqual(len(sys_data["component_versions"]), 8)
        self.assertIn("syllabus_scheduler", sys_data)

        # Confirm admin review delete moderation works
        del_r = self.client.delete(
            f"/api/v1/admin/reviews/{rev_id}",
            headers=self._hdr(self.admin_token),
        )
        self.assertEqual(del_r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
