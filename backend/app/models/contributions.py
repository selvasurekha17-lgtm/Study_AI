"""Student question-paper contribution submissions and persistent in-app notifications."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class QuestionPaperSubmission(Base):
    __tablename__ = "question_paper_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    academic_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    class_level: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    exam_type: Mapped[str] = mapped_column(
        String(60), default="CBSE Board Examination", nullable=False
    )  # CBSE Board Examination | Model Examination | School Examination | Other
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_subject: Mapped[str | None] = mapped_column(String(80), nullable=True)
    detected_class: Mapped[str | None] = mapped_column(String(40), nullable=True)
    validation_status: Mapped[str] = mapped_column(
        String(40), default="valid", nullable=False, index=True
    )  # valid | needs_manual_review | unsupported_subject | subject_mismatch | unrelated | duplicate | invalid_pdf
    validation_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    validation_message: Mapped[str] = mapped_column(Text, default="", nullable=False)

    submission_status: Mapped[str] = mapped_column(
        String(30), default="pending_review", nullable=False, index=True
    )  # pending_review | under_review | approved | rejected
    approved_paper_id: Mapped[int | None] = mapped_column(
        ForeignKey("question_papers.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        Index("ix_qp_sub_status_created", "submission_status", "created_at"),
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    notification_type: Mapped[str] = mapped_column(
        String(60), nullable=False, index=True
    )  # paper_submitted | paper_approved | paper_rejected
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        Index("ix_notif_recipient_unread", "recipient_id", "is_read", "created_at"),
    )
