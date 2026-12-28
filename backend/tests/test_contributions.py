"""End-to-end tests for Student Question Paper Contribution, Validation, Notifications & Admin Approval."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

import fitz

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'contrib_test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(Path(_TMP_DIR.name, "uploads"))
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["ENVIRONMENT"] = "development"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


def _make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


class TestQuestionPaperContributions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()
        cls.student_a = cls._register_login("Ananya Iyer", "ananya.qp@example.com", "Pass12345")
        cls.student_b = cls._register_login("Vikram Das", "vikram.qp@example.com", "Pass12345")
        cls.admin = cls._login(settings.DEMO_ADMIN_EMAIL, settings.DEMO_ADMIN_PASSWORD)

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    @classmethod
    def _login(cls, email: str, password: str) -> str:
        r = cls.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()["access_token"]

    @classmethod
    def _register_login(cls, name: str, email: str, password: str) -> str:
        cls.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": name,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
        )
        return cls._login(email, password)

    @staticmethod
    def _hdr(token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def _upload(self, token: str, subject: str, pdf_bytes: bytes, filename="paper.pdf", year="2025", exam="CBSE Board Examination"):
        return self.client.post(
            "/api/v1/question-papers/submit",
            headers=self._hdr(token),
            data={
                "subject_name": subject,
                "academic_year": year,
                "class_level": "12",
                "exam_type": exam,
                "description": "Test contribution",
            },
            files={"file": (filename, pdf_bytes, "application/pdf")},
        )

    def test_01_valid_physics_and_chemistry_and_full_approval_flow(self):
        phys_pdf = _make_pdf_bytes(
            "CBSE Class XII Senior School Certificate Examination 2025\n"
            "Subject: Physics (042)   Time Allowed: 3 hours   Maximum Marks: 70\n"
            "Section A\n"
            "1. State Gauss law in electrostatics and write electric field formula.\n"
            "2. Explain photoelectric effect and de Broglie wavelength.\n"
            "3. Derive lens maker formula for refraction and diffraction.\n"
            "4. Apply Kirchhoff rules and Wheatstone bridge with a capacitor.\n"
        )
        r = self._upload(self.student_a, "Physics", phys_pdf, "physics_2025.pdf")
        self.assertEqual(r.status_code, 201, r.text)
        sub_id = r.json()["id"]
        self.assertEqual(r.json()["submission_status"], "pending_review")
        self.assertEqual(r.json()["validation_status"], "valid")

        # Duplicate exact PDF MUST be blocked (409)
        r_dup = self._upload(self.student_a, "Physics", phys_pdf, "physics_copy.pdf")
        self.assertEqual(r_dup.status_code, 409)
        self.assertEqual(r_dup.json()["detail"]["error_code"], "duplicate")

        # Admin MUST receive persistent unread notification
        unread = self.client.get("/api/v1/notifications/unread-count", headers=self._hdr(self.admin)).json()
        self.assertGreaterEqual(unread["unread_count"], 1)
        notifs = self.client.get("/api/v1/notifications", headers=self._hdr(self.admin)).json()
        self.assertTrue(any(n["title"] == "New Question Paper Submitted" and n["entity_id"] == sub_id for n in notifs))

        # Mark notification read
        first_id = notifs[0]["id"]
        self.assertEqual(
            self.client.post(f"/api/v1/notifications/{first_id}/read", headers=self._hdr(self.admin)).status_code,
            200,
        )

        # Student B MUST NOT view Student A's submission PDF
        self.assertEqual(
            self.client.get(
                f"/api/v1/question-papers/my-submissions/{sub_id}/file",
                headers=self._hdr(self.student_b),
            ).status_code,
            404,
        )
        self.assertEqual(
            len(self.client.get("/api/v1/question-papers/my-submissions", headers=self._hdr(self.student_b)).json()),
            0,
        )

        # Student MUST NOT access admin approval queue (403)
        self.assertEqual(
            self.client.get("/api/v1/admin/question-papers/pending", headers=self._hdr(self.student_a)).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/admin/question-papers/{sub_id}/approve",
                headers=self._hdr(self.student_a),
            ).status_code,
            403,
        )

        # Admin previews submission & PDF
        detail = self.client.get(f"/api/v1/admin/question-papers/{sub_id}", headers=self._hdr(self.admin))
        self.assertEqual(detail.status_code, 200)
        self.assertIn("Gauss law", detail.json()["extracted_text"])
        pdf_resp = self.client.get(f"/api/v1/admin/question-papers/{sub_id}/file", headers=self._hdr(self.admin))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.headers["content-type"], "application/pdf")

        # Admin approves -> enters central repository
        appr = self.client.post(f"/api/v1/admin/question-papers/{sub_id}/approve", headers=self._hdr(self.admin))
        self.assertEqual(appr.status_code, 200, appr.text)
        paper_id = appr.json()["approved_paper_id"]
        self.assertIsNotNone(paper_id)

        # Duplicate approval MUST be rejected (409)
        dup_appr = self.client.post(f"/api/v1/admin/question-papers/{sub_id}/approve", headers=self._hdr(self.admin))
        self.assertEqual(dup_appr.status_code, 409)

        # Another student CAN now see and download the approved paper from central repository
        repo = self.client.get("/api/v1/question-papers/repository", headers=self._hdr(self.student_b))
        self.assertEqual(repo.status_code, 200)
        self.assertTrue(any(p["id"] == paper_id for p in repo.json()))
        dl = self.client.get(f"/api/v1/question-papers/repository/{paper_id}/file", headers=self._hdr(self.student_b))
        self.assertEqual(dl.status_code, 200)

        # Student A got approval notification
        st_notifs = self.client.get("/api/v1/notifications", headers=self._hdr(self.student_a)).json()
        self.assertTrue(any(n["notification_type"] == "paper_approved" for n in st_notifs))

    def test_02_validation_rejects_tamil_mismatch_invalid_and_unrelated(self):
        # 1. Selecting Tamil directly -> Subject Not Supported
        simple_pdf = _make_pdf_bytes("Class 12 question paper sample text")
        r_tamil_sel = self._upload(self.student_a, "Tamil", simple_pdf, "tamil.pdf")
        self.assertEqual(r_tamil_sel.status_code, 400)
        self.assertIn("Subject Not Supported", r_tamil_sel.json()["detail"]["message"])
        self.assertIn("Tamil", r_tamil_sel.json()["detail"]["message"])

        # 2. Selecting Physics but uploading Tamil/unsupported keywords -> blocked!
        tamil_content_pdf = _make_pdf_bytes(
            "Class XII Tamil Question Paper 2025\n"
            "Subject: Tamil Thirukkural Sangam literature exam\n"
            "Answer all questions from Tamil prose and grammar.\n"
        )
        r_mismatch = self._upload(self.student_a, "Physics", tamil_content_pdf, "phys_tamil.pdf")
        self.assertEqual(r_mismatch.status_code, 400)
        self.assertIn("does not appear to match", r_mismatch.json()["detail"]["message"])

        # 3. Selecting Physics but uploading Chemistry content -> subject_mismatch!
        chem_pdf = _make_pdf_bytes(
            "CBSE Class XII Chemistry (043) Question Paper 2025\n"
            "Maximum Marks: 70   Time Allowed: 3 hours\n"
            "1. Explain Nernst equation and Raoult law for colligative properties.\n"
            "2. Differentiate between SN1 and SN2 haloalkane reactions and aldol condensation.\n"
            "3. Write IUPAC name of coordination compound and ligand.\n"
        )
        r_chem_wrong = self._upload(self.student_a, "Physics", chem_pdf, "chem_as_phys.pdf")
        self.assertEqual(r_chem_wrong.status_code, 400)
        self.assertEqual(r_chem_wrong.json()["detail"]["error_code"], "subject_mismatch")

        # 4. Invalid/corrupt PDF -> 400
        r_bad = self._upload(self.student_a, "Physics", b"not a real pdf file", "fake.pdf")
        self.assertEqual(r_bad.status_code, 400)

        # 5. Unrelated document -> 400
        unrelated_pdf = _make_pdf_bytes(
            "Grocery shopping list for the weekend party in the garden. "
            "Remember to buy fresh vegetables, bread, juice, napkins, balloons, "
            "candles, paper cups, and birthday cake before five in the evening."
        )
        r_unrel = self._upload(self.student_a, "Physics", unrelated_pdf, "grocery.pdf")
        self.assertEqual(r_unrel.status_code, 400)
        self.assertEqual(r_unrel.json()["detail"]["error_code"], "unrelated")

    def test_03_valid_chemistry_rejection_with_reason_and_notification(self):
        chem_pdf = _make_pdf_bytes(
            "CBSE Class XII Chemistry (043) Model Examination 2025\n"
            "Maximum Marks: 70   Time Allowed: 3 hours\n"
            "1. Explain Nernst equation, electrode potential, and molarity.\n"
            "2. Describe aldol condensation, ketone, aldehyde, and carboxylic acids.\n"
            "3. Discuss chemical kinetics rate constant and Arrhenius equation.\n"
        )
        r = self._upload(self.student_b, "Chemistry", chem_pdf, "chem_model_2025.pdf", exam="Model Examination")
        self.assertEqual(r.status_code, 201, r.text)
        sub_id = r.json()["id"]

        # Admin rejects with reason
        rej = self.client.post(
            f"/api/v1/admin/question-papers/{sub_id}/reject",
            headers=self._hdr(self.admin),
            json={"rejection_reason": "Missing pages 3 and 4 of the question paper."},
        )
        self.assertEqual(rej.status_code, 200, rej.text)
        self.assertEqual(rej.json()["submission_status"], "rejected")

        # Student receives rejection notification containing exact reason
        notifs = self.client.get("/api/v1/notifications", headers=self._hdr(self.student_b)).json()
        self.assertTrue(
            any(
                n["notification_type"] == "paper_rejected"
                and "Missing pages 3 and 4" in n["message"]
                for n in notifs
            )
        )

        # Rejected paper MUST NOT appear in central repository
        repo = self.client.get("/api/v1/question-papers/repository", headers=self._hdr(self.student_a)).json()
        self.assertFalse(any("chem_model_2025" in (p.get("original_filename") or "") for p in repo))


if __name__ == "__main__":
    unittest.main()
