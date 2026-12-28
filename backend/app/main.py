"""FastAPI application entrypoint for AI ExamPrep."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, ai, analytics, auth, chatbot, contributions, curriculum, games, notifications, reviews, tests, version
from app.config import settings
from app.core.rate_limit import RateLimitMiddleware
from app.database import Base, SessionLocal, engine
import app.models  # noqa: F401 - register all tables


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure database schema exists (Alembic migrations are also provided for PostgreSQL)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.SEED_DEMO_DATA:
            from app.seed.seed_data import seed_database

            seed_database(db)
        # Always ensure expanded game pool, real app version, and Lottie asset metadata are synced
        from app.seed.expanded_games import seed_expanded_games
        from app.services.version_service import sync_app_version, sync_lottie_buddy_asset

        seed_expanded_games(db)
        sync_app_version(db)
        sync_lottie_buddy_asset(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="AI ExamPrep API",
    description="Intelligent CBSE Class 12 Board Examination Preparation Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# Security & CORS middleware
app.add_middleware(RateLimitMiddleware, requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)
cors_kwargs = dict(
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
if settings.ENVIRONMENT == "development":
    # Allow localhost / 127.0.0.1 dev servers on any port (e.g., 5173, 5174, 3000)
    cors_kwargs["allow_origin_regex"] = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

app.add_middleware(CORSMiddleware, **cors_kwargs)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database_dialect": "sqlite" if settings.is_sqlite else "postgresql",
        "llm_provider": settings.LLM_PROVIDER,
        "ai_configured": settings.has_configured_llm_key,
        "ocr_engine": settings.OCR_ENGINE,
    }


prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(ai.router, prefix=prefix)
app.include_router(chatbot.router, prefix=prefix)
app.include_router(contributions.router, prefix=prefix)
app.include_router(notifications.router, prefix=prefix)
app.include_router(curriculum.router, prefix=prefix)
app.include_router(tests.router, prefix=prefix)
app.include_router(analytics.router, prefix=prefix)
app.include_router(games.router, prefix=prefix)
app.include_router(reviews.router, prefix=prefix)
app.include_router(version.router, prefix=prefix)
app.include_router(admin.router, prefix=prefix)
