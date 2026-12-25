"""Test sessions, test questions, student answers, and uploaded handwritten images."""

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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import utcnow


class Test(Base):
    __tablename__ = "tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id: Mapped[int | None] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True, index=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    selection_mode: Mapped[str] = mapped_column(
        String(40), default="full_syllabus", nullable=False
    )  # full_syllabus | chapter | topic | pyq | custom
    attempt_mode: Mapped[str] = mapped_column(String(20), default="fresh", nullable=False)  # fresh | revision
    difficulty: Mapped[str] = mapped_column(String(20), default="mixed", nullable=False)
    question_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    marks_filter: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)

    is_timed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    obtained_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_mcq_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_mcq_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    descriptive_marks_obtained: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    descriptive_marks_total: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20), default="in_progress", nullable=False, index=True
    )  # in_progress | submitted | evaluated
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student: Mapped["User"] = relationship(back_populates="tests")
    test_questions: Mapped[list["TestQuestion"]] = relationship(
        back_populates="test", cascade="all, delete-orphan", order_by="TestQuestion.order_index"
    )
    answers: Mapped[list["StudentAnswer"]] = relationship(back_populates="test", cascade="all, delete-orphan")


class TestQuestion(Base):
    __tablename__ = "test_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, nullable=False)

    test: Mapped["Test"] = relationship(back_populates="test_questions")
    question: Mapped["Question"] = relationship()

    # Repetition is allowed: multiple instances of the same question_id may exist
    # inside one test, each uniquely identified by (test_id, order_index).
    __table_args__ = (UniqueConstraint("test_id", "order_index", name="uq_test_order_unique"),)


class StudentAnswer(Base):
    __tablename__ = "student_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True)
    test_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("test_questions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    answer_mode: Mapped[str] = mapped_column(String(20), default="typed", nullable=False)  # mcq | typed | handwritten | hybrid
    selected_option_label: Mapped[str | None] = mapped_column(String(4), nullable=True)
    typed_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_verified_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_flagged_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    test: Mapped["Test"] = relationship(back_populates="answers")
    images: Mapped[list["AnswerImage"]] = relationship(back_populates="student_answer", cascade="all, delete-orphan")
    evaluation: Mapped["Evaluation | None"] = relationship(
        back_populates="student_answer", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("test_question_id", name="uq_answer_per_test_question_slot"),
        Index("ix_answer_student_test", "student_id", "test_id"),
    )


class AnswerImage(Base):
    __tablename__ = "answer_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_answer_id: Mapped[int] = mapped_column(
        ForeignKey("student_answers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    preprocessed_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    ocr_engine_used: Mapped[str | None] = mapped_column(String(60), nullable=True)
    ocr_extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_status: Mapped[str] = mapped_column(
        String(30), default="uploaded", nullable=False
    )  # uploaded | processed | edited | failed | manual_required
    preprocessing_notes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    student_answer: Mapped["StudentAnswer"] = relationship(back_populates="images")
