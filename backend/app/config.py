"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), str(BASE_DIR.parent / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI ExamPrep"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Database: PostgreSQL in production/Docker; SQLite local fallback if unset.
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'data' / 'ai_examprep.db').as_posix()}"

    # Security
    SECRET_KEY: str = Field(
        default="dev-only-change-this-secret-key-before-deploying-to-production-32c"
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    SHORT_SESSION_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    NON_REMEMBER_REFRESH_HOURS: int = 8

    # CORS & Rate Limiting
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    RATE_LIMIT_PER_MINUTE: int = 180

    # Uploads
    UPLOAD_DIR: str = str(BASE_DIR / "data" / "uploads")
    MAX_UPLOAD_SIZE_MB: int = 10

    # Modular AI settings (keys read exclusively from environment / backend/.env)
    LLM_PROVIDER: str = "none"  # none | openai | gemini | anthropic
    AI_API_TIMEOUT_SECONDS: float = 30.0
    AI_MAX_RETRIES: int = 1
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-20241022"
    OCR_ENGINE: str = "auto"  # auto | gemini | paddleocr | trocr | tesseract | none
    TESSERACT_CMD: str = ""   # Optional explicit path to tesseract.exe (auto-detected on Windows)
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # AI Answer-Key Confidence Thresholds (configurable via backend/.env)
    ANSWER_KEY_HIGH_CONFIDENCE: float = 0.85    # >= auto-graded directly
    ANSWER_KEY_MEDIUM_CONFIDENCE: float = 0.65  # 2nd independent verification pass; below = PENDING_REVIEW

    @property
    def active_llm_key_env_name(self) -> str | None:
        provider = self.LLM_PROVIDER.lower().strip()
        return {
            "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
        }.get(provider)

    @property
    def active_llm_model(self) -> str:
        provider = self.LLM_PROVIDER.lower().strip()
        return {
            "openai": self.OPENAI_MODEL,
            "gemini": self.GEMINI_MODEL,
            "anthropic": self.ANTHROPIC_MODEL,
        }.get(provider, "none")

    @property
    def has_configured_llm_key(self) -> bool:
        provider = self.LLM_PROVIDER.lower().strip()
        if provider == "openai":
            return bool(self.OPENAI_API_KEY.strip())
        if provider == "gemini":
            return bool(self.GEMINI_API_KEY.strip())
        if provider == "anthropic":
            return bool(self.ANTHROPIC_API_KEY.strip())
        return False

    # Seed settings
    SEED_DEMO_DATA: bool = True
    DEMO_ADMIN_EMAIL: str = "admin@aiexamprep.edu"
    DEMO_ADMIN_PASSWORD: str = "Admin@ExamPrep2026!"
    DEMO_STUDENT_EMAIL: str = "student@aiexamprep.edu"
    DEMO_STUDENT_PASSWORD: str = "Student@ExamPrep2026!"

    # Game rules (server-enforced)
    GAME_SESSION_DURATION_SECONDS: int = 300  # 5 minutes
    GAME_COOLDOWN_SECONDS: int = 3600  # 1 hour

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
