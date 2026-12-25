"""Question history (anti-repetition), performance analytics, and study recommendations."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class QuestionHistory(Base):
    __tablename__ = "question_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    last_test_id: Mapped[int | None] = mapped_column(ForeignKey("tests.id", ondelete="SET NULL"), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    best_score_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_score_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ever_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("student_id", "question_id", name="uq_student_question_history"),
        Index("ix_qhist_student_ratio", "student_id", "last_score_ratio"),
    )


class StudentPerformance(Base):
    __tablename__ = "student_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id: Mapped[int | None] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"), nullable=True, index=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), nullable=True, index=True)

    tests_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    questions_attempted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    questions_correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_marks_obtained: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_marks_possible: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    average_percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    highest_percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    improvement_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_time_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_perf_lookup", "student_id", "subject_id", "chapter_id", "topic_id"),
    )


class StudyRecommendation(Base):
    __tablename__ = "study_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id: Mapped[int | None] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="SET NULL"), nullable=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # high | medium | low
    recommendation_type: Mapped[str] = mapped_column(String(40), default="revise", nullable=False)  # revise | practice | derivation | diagram | numerical
    reason_metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    suggested_day: Mapped[str | None] = mapped_column(String(20), nullable=True)  # Monday..Sunday
    suggested_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
