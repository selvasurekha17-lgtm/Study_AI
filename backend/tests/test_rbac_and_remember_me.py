"""Comprehensive tests for strict role-based access control and Remember Me persistent auth."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'rbac_remember_test.db').as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["ENVIRONMENT"] = "development"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


class TestRBACAndRememberMe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()
        cls.student_email = "student.rbac@example.com"
        cls.student_pw = "Pass12345"
        cls.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Kavya Rao",
                "email": cls.student_email,
                "password": cls.student_pw,
                "confirm_password": cls.student_pw,
            },
        )

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    @staticmethod
    def _hdr(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def test_01_remember_me_cookie_rotation_reuse_and_logout_revocation(self):
        c = TestClient(app)
        with c:
            # 1. Login WITH remember_me=True -> persistent HttpOnly cookie with Max-Age
            r = c.post(
                "/api/v1/auth/login",
                json={
                    "email": self.student_email,
                    "password": self.student_pw,
                    "remember_me": True,
                },
            )
            self.assertEqual(r.status_code, 200, r.text)
            set_cookie = r.headers.get("set-cookie", "")
            self.assertIn("ai_examprep_refresh=", set_cookie)
            self.assertIn("HttpOnly", set_cookie)
            self.assertIn("Max-Age=", set_cookie)
            old_cookie_val = c.cookies.get("ai_examprep_refresh")
            self.assertTrue(old_cookie_val)

            # 2. Refresh rotates token & issues fresh access JWT
            r_ref = c.post("/api/v1/auth/refresh")
            self.assertEqual(r_ref.status_code, 200, r_ref.text)
            self.assertTrue(r_ref.json()["remember_me"])
            self.assertTrue(r_ref.json()["access_token"])
            new_cookie_val = c.cookies.get("ai_examprep_refresh")
            self.assertNotEqual(old_cookie_val, new_cookie_val)

            # 3. Reusing revoked old refresh token MUST fail 401
            c_reuse = TestClient(app)
            with c_reuse:
                c_reuse.cookies.set("ai_examprep_refresh", old_cookie_val)
                r_reuse = c_reuse.post("/api/v1/auth/refresh")
                self.assertEqual(r_reuse.status_code, 401)

            # 4. Login WITHOUT remember_me -> session cookie (no Max-Age)
            r_short = c.post(
                "/api/v1/auth/login",
                json={
                    "email": self.student_email,
                    "password": self.student_pw,
                    "remember_me": False,
                },
            )
            self.assertEqual(r_short.status_code, 200)
            short_cookie = r_short.headers.get("set-cookie", "")
            self.assertIn("ai_examprep_refresh=", short_cookie)
            self.assertNotIn("Max-Age=", short_cookie)

            # 5. Logout revokes session & clears cookie
            r_out = c.post("/api/v1/auth/logout")
            self.assertEqual(r_out.status_code, 200)
            r_after = c.post("/api/v1/auth/refresh")
            self.assertEqual(r_after.status_code, 401)

    def test_02_strict_student_and_admin_rbac(self):
        # Unauthenticated -> 401
        self.assertEqual(self.client.get("/api/v1/admin/overview").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/analytics/dashboard").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/tests").status_code, 401)

        s_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.student_email, "password": self.student_pw, "remember_me": True},
        )
        s_tok = s_login.json()["access_token"]
        s_id = s_login.json()["user"]["id"]

        a_login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": settings.DEMO_ADMIN_EMAIL,
                "password": settings.DEMO_ADMIN_PASSWORD,
                "remember_me": True,
            },
        )
        a_tok = a_login.json()["access_token"]

        # Student BLOCKED from admin APIs -> 403
        for path in ("/api/v1/admin/overview", "/api/v1/admin/students", "/api/v1/admin/audit-logs"):
            self.assertEqual(self.client.get(path, headers=self._hdr(s_tok)).status_code, 403)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/admin/students/{s_id}/status",
                headers=self._hdr(s_tok),
                json={"is_active": False},
            ).status_code,
            403,
        )

        # Admin BLOCKED from student-only exam/game/personal-analytics/review APIs -> 403
        for path in (
            "/api/v1/tests",
            "/api/v1/analytics/dashboard",
            "/api/v1/analytics/performance",
            "/api/v1/analytics/recommendations",
            "/api/v1/games/hub",
            "/api/v1/games/brain-break/hub",
            "/api/v1/reviews/mine",
        ):
            r = self.client.get(path, headers=self._hdr(a_tok))
            self.assertEqual(r.status_code, 403, f"Admin should be blocked from {path}, got {r.status_code}")

        self.assertEqual(
            self.client.post(
                "/api/v1/tests/generate",
                headers=self._hdr(a_tok),
                json={"subject_id": 1, "num_questions": 2},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/reviews",
                headers=self._hdr(a_tok),
                json={"rating": 5, "category": "ui", "comment": "Admin cannot post student review"},
            ).status_code,
            403,
        )

    def test_03_admin_student_search_status_toggle_and_audit_logs(self):
        a_tok = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": settings.DEMO_ADMIN_EMAIL,
                "password": settings.DEMO_ADMIN_PASSWORD,
                "remember_me": False,
            },
        ).json()["access_token"]

        found = self.client.get(
            "/api/v1/admin/students?search=kavya",
            headers=self._hdr(a_tok),
        )
        self.assertEqual(found.status_code, 200)
        self.assertEqual(len(found.json()), 1)
        sid = found.json()[0]["id"]

        # Deactivate student
        deact = self.client.patch(
            f"/api/v1/admin/students/{sid}/status",
            headers=self._hdr(a_tok),
            json={"is_active": False},
        )
        self.assertEqual(deact.status_code, 200)
        self.assertFalse(deact.json()["is_active"])

        # Deactivated student cannot log in (403)
        blocked = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.student_email, "password": self.student_pw},
        )
        self.assertEqual(blocked.status_code, 403)

        # Reactivate student
        react = self.client.patch(
            f"/api/v1/admin/students/{sid}/status",
            headers=self._hdr(a_tok),
            json={"is_active": True},
        )
        self.assertEqual(react.status_code, 200)
        self.assertTrue(react.json()["is_active"])

        # Audit logs record status changes and never leak secrets
        logs = self.client.get("/api/v1/admin/audit-logs?limit=50", headers=self._hdr(a_tok))
        self.assertEqual(logs.status_code, 200)
        actions = [x["action"] for x in logs.json()]
        self.assertIn("student_account_status_changed", actions)
        self.assertNotIn("password_hash", logs.text)

        # Chatbot welcome greeting uses exact authenticated name
        s_tok = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.student_email, "password": self.student_pw},
        ).json()["access_token"]
        meta = self.client.get("/api/v1/chatbot/meta", headers=self._hdr(s_tok)).json()
        self.assertEqual(meta["greeting"], "Welcome, Kavya! I'm Lottie Buddy. How can I help you today?")


if __name__ == "__main__":
    unittest.main()
