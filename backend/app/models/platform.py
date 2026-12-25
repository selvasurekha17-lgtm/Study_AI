"""Platform activity, student reviews, version history, and syllabus monitoring models."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class StudentLoginSession(Base):
    __tablename__ = "student_login_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    login_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    logout_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (Index("ix_login_sess_user_login", "user_id", "login_at"),)


class StudentReview(Base):
    __tablename__ = "student_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    category: Mapped[str] = mapped_column(
        String(40), default="overall", nullable=False, index=True
    )  # overall | chatbot | tests | games | ui
    subject_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    admin_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class LottieBuddyVersion(Base):
    __tablename__ = "lottie_buddy_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    chatbot_name: Mapped[str] = mapped_column(String(100), default="Lottie Buddy1", nullable=False)
    component_name: Mapped[str] = mapped_column(String(120), nullable=False)
    asset_name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_path: Mapped[str] = mapped_column(String(255), nullable=False)
    asset_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    update_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_name: Mapped[str] = mapped_column(String(120), default="System", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


class SyllabusVersion(Base):
    __tablename__ = "syllabus_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    academic_session: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(
        String(300),
        default="https://cbseacademic.nic.in/curriculum_2025.html",
        nullable=False,
    )
    version_number: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    update_status: Mapped[str] = mapped_column(
        String(30), default="current", nullable=False, index=True
    )  # current | updated | unchanged | error | pending_check
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_successful_update_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    subject_changes: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    extraction_errors: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


class AppVersionHistory(Base):
    __tablename__ = "app_version_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version_number: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_by_name: Mapped[str] = mapped_column(String(120), default="System", nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
