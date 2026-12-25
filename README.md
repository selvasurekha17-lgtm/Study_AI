# AI ExamPrep — Intelligent CBSE Class 12 Examination Preparation Platform

**AI ExamPrep** is a full-stack, futuristic EdTech web application built **exclusively for CBSE Class 12 students**. It combines a dark glassmorphic 3D interface (React + Vite + TypeScript + Tailwind + Framer Motion + Three.js / React Three Fiber + Recharts) with a modular FastAPI + SQLAlchemy 2.0 + PostgreSQL backend and real AI/ML modules for PDF question ingestion, OpenCV image preprocessing, pluggable OCR, strict marking-scheme-based rubric evaluation, analytics, personalised study planning, and subject-specific formula games.

> **Important Note on Demonstration Data**
> When no external CBSE dataset has been imported yet, the seed script inserts clearly labeled **`[DEMO]`** items (`is_demo=True`). These are **not** represented as official historical CBSE board papers. Administrators can ingest real CBSE PDFs and marking schemes through the protected **Admin Console → PDF Ingestion** workflow.

---

## Architecture & Folder Structure

```text
d:\Study_AI\
├── .env.example                 # Safe environment template (no secrets committed)
├── docker-compose.yml           # PostgreSQL 16 + FastAPI backend + Vite frontend
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini              # Alembic migrations configuration
│   ├── alembic/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, security headers, rate limiter
│   │   ├── config.py            # Pydantic settings
│   │   ├── database.py          # SQLAlchemy 2.0 engine & session factory
│   │   ├── models/              # 25 relational tables (users, curriculum, questions, rubrics, exams, evals, analytics, games, audit)
│   │   ├── schemas/             # Pydantic v2 request/response validation
│   │   ├── core/                # Argon2id hashing, JWT, rate limiter, magic-byte upload validator
│   │   ├── ai/                  # Modular AI services:
│   │   │   ├── image_preprocess.py  # OpenCV shadow norm, CLAHE, denoise, deskew, adaptive threshold
│   │   │   ├── ocr_service.py       # Pluggable PaddleOCR / TrOCR / Tesseract (never fabricates OCR text)
│   │   │   ├── pdf_extractor.py     # PyMuPDF parser for admin PDF ingestion + duplicate flagging
│   │   │   ├── similarity.py        # Fast TF-IDF default, optional SentenceTransformers
│   │   │   ├── llm_provider.py      # Modular OpenAI / Gemini / Anthropic / None
│   │   │   ├── evaluator.py         # Strict marking-scheme-based rubric evaluator
│   │   │   └── recommender.py       # Weak-topic & weekly study plan generator
│   │   ├── services/            # Test generation (Fresh vs Revision), analytics, game cooldown engine
│   │   ├── api/                 # auth, curriculum, tests, analytics, games, admin routers
│   │   └── seed/seed_data.py    # Idempotent Class 12 [DEMO] dataset
│   └── tests/test_api.py        # Automated end-to-end backend test suite
└── frontend/
    ├── package.json
    ├── Dockerfile
    ├── vite.config.ts
    └── src/
        ├── api/                 # Typed REST API client + authorized private image fetcher
        ├── context/             # AuthContext, ToastContext
        ├── components/
        │   ├── layout/          # Navbar, Footer, AppShell (9-item sidebar + Admin link)
        │   ├── three/           # HeroScene, SubjectCard3D, Trophy3D (R3F + reduced-motion fallback)
        │   └── ui/              # AnimatedCounter, CircularProgress, CelebrationBanner, LoadingScreen
        └── pages/               # Landing, Auth, Dashboard, Subjects, Test Generator, Exam Interface,
                                 # Results, Performance, Recommendations, Formula Games, History, Profile, Admin
```

---

## Core Guarantees Implemented

- **CBSE Class 12 Only**: Exactly 6 subjects — Physics, Chemistry (with Organic Chemistry chapters nested inside Chemistry), Mathematics, Biology, Computer Science, and English. No Class 11 anywhere.
- **No Student Question Uploads**: All question papers are curated, ingested, deduplicated, and approved exclusively by Administrators (`role=admin`).
- **Fresh vs Revision Anti-Repetition**: Per-student `question_history` prevents repeating attempted questions in **Fresh** mode and returns an explicit `409 Conflict` when insufficient unused questions remain instead of silently repeating. **Revision** mode prioritizes previously incorrect or partially correct questions.
- **Strict Rubric-Based Evaluation**: Descriptive answers are scored strictly point-by-point against stored `marking_points` with co-occurring clause validation, accepted alternative phrases, concept deduplication (`concept_key`), misconception penalties, and low-confidence manual review flagging.
  - Verified case: For *"Explain the working principle of an electrochemical cell"* (3 marks), answering *"Chemical energy is converted into electrical energy through oxidation and reduction reactions."* strictly awards **1/3** (not 3/3).
- **Handwritten Sheet Pipeline**: Private authenticated uploads (JPG/JPEG/PNG/PDF, magic-byte & size validated), real OpenCV preprocessing, pluggable OCR, student-editable text verification before evaluation.
- **Server-Enforced Game Rules**: 5-minute sprint sessions and 1-hour post-session cooldowns enforced strictly via server-side UTC timestamps (`429 Too Many Requests` when locked).
- **Non-Overlapping Motivational Tiers**: `0–25%`, `26–40%`, `41–60%`, `61–80%`, `81–100%` with gentle encouragement for lower scores and 3D trophy + confetti celebration for top scores.

---

## Database Schema (PostgreSQL Primary)

All 25 relational tables include foreign keys, indexes, constraints, and UTC timestamps:

- `users`, `student_profiles`, `password_reset_tokens`, `audit_logs`
- `subjects`, `chapters`, `topics`
- `question_papers`, `questions`, `question_options`, `marking_schemes`, `marking_points`
- `tests`, `test_questions`, `student_answers`, `answer_images`
- `evaluations`, `evaluation_points`
- `question_history`, `student_performance`, `study_recommendations`
- `game_items`, `game_sessions`, `achievements`, `student_achievements`

---

## Quick Start

### Option A: Docker Compose (PostgreSQL 16 + Backend + Frontend)

```bash
cp .env.example .env
# Edit .env with a strong SECRET_KEY and optional LLM API keys
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API & Swagger Docs: http://localhost:8000/docs

### Option B: Local Development

#### 1. Backend
```powershell
cd backend
python -m pip install -r requirements.txt
# Optional: set DATABASE_URL to PostgreSQL (defaults to local SQLite ./data/ai_examprep.db if unset)
uvicorn app.main:app --reload --port 8000
```

#### 2. Frontend
```powershell
cd frontend
npm install   # (On Windows PowerShell with restricted scripts, use: npm.cmd install)
npm run dev   # (or: npm.cmd run dev)
```

### Demo Accounts (Development Only)
- **Student**: `student@aiexamprep.edu` / `Student@ExamPrep2026!`
- **Admin**: `admin@aiexamprep.edu` / `Admin@ExamPrep2026!`

Change or disable demo seeding (`SEED_DEMO_DATA=false`) before deploying to production.

---

## Running Migrations (PostgreSQL)

```bash
cd backend
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

---

## Running Tests & Checks

### Backend Test Suite
```powershell
python -m unittest discover -s backend/tests -v
```
Tests cover:
1. Health check & strict CBSE Class 12 subject rules (no separate Organic Chemistry).
2. Registration, duplicate email rejection (`409`), Argon2id hashing, and RBAC (`403` for students on admin routes).
3. Strict electrochemical cell rubric evaluation (partial answer = `1/3`, full answer = `3/3`, swapped-electrode wrong answer = `0/3`).
4. Test generation, no answer-key leakage, autosave, invalid magic-byte upload rejection (`400`), submission, detailed results, analytics updates, and Fresh test exhaustion (`409`).
5. Formula Challenge Game 5-minute session & server-side 1-hour cooldown (`429`).

### Frontend Typecheck & Production Build
```powershell
cd frontend
npm run typecheck
npm run build
```

---

## Optional AI / OCR Configuration

Configure in `.env` (never place API keys in `frontend/.env`):
- `LLM_PROVIDER`: `none` (deterministic strict rubric default) | `openai` | `gemini` | `anthropic`
- `OCR_ENGINE`: `auto` | `paddleocr` | `trocr` | `tesseract` | `none`
- `USE_SENTENCE_TRANSFORMERS`: `true` to enable local `all-MiniLM-L6-v2` embeddings (defaults to fast scikit-learn TF-IDF).

---

## Production Deployment & Security Checklist

1. Set `ENVIRONMENT=production`, `SEED_DEMO_DATA=false`, and generate a random `SECRET_KEY`.
2. Use PostgreSQL 16 with automated daily `pg_dump` backups and TLS connections.
3. Serve behind HTTPS reverse proxy (Nginx / Caddy / Cloudflare) with restricted `CORS_ORIGINS`.
4. Store uploaded handwritten answer sheets in private encrypted object storage (S3/GCS private bucket) — never expose publicly.
5. Configure SMTP email delivery for production password reset tokens.
6. Keep `tesseract-ocr` or PaddleOCR installed on the backend worker for automated handwritten text extraction.
