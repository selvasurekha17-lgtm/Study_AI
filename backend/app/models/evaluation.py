"""Strict rubric-based evaluation results and per-point breakdown."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import utcnow


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_answer_id: Mapped[int] = mapped_column(
        ForeignKey("student_answers.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True)

    max_marks: Mapped[float] = mapped_column(Float, nullable=False)
    awarded_marks: Mapped[float] = mapped_column(Float, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evaluation_method: Mapped[str] = mapped_column(
        String(50), default="deterministic_rubric", nullable=False
    )  # exact_mcq | deterministic_rubric | hybrid_llm_rubric | manual_override
    provider_used: Mapped[str] = mapped_column(String(50), default="deterministic", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    needs_manual_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    review_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    reviewed_by_admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    incorrect_concepts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    suggested_answer: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    student_answer: Mapped["StudentAnswer"] = relationship(back_populates="evaluation")
    point_results: Mapped[list["EvaluationPoint"]] = relationship(
        back_populates="evaluation", cascade="all, delete-orphan"
    )


class EvaluationPoint(Base):
    __tablename__ = "evaluation_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(
        ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    marking_point_id: Mapped[int | None] = mapped_column(
        ForeignKey("marking_points.id", ondelete="SET NULL"), nullable=True
    )
    point_description: Mapped[str] = mapped_column(Text, nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, nullable=False)
    awarded_marks: Mapped[float] = mapped_column(Float, nullable=False)
    achieved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    matched_phrase: Mapped[str | None] = mapped_column(String(255), nullable=True)

    evaluation: Mapped["Evaluation"] = relationship(back_populates="point_results")
