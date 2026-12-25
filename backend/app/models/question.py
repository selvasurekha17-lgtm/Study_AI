"""Question bank, question papers, options, and strict marking schemes."""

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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import utcnow


class QuestionPaper(Base):
    __tablename__ = "question_papers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    class_level: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    academic_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    paper_type: Mapped[str] = mapped_column(
        String(40), default="previous_year", nullable=False
    )  # previous_year | sample_paper | marking_scheme | supplementary | demo
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stored_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending | processed | reviewed | approved | failed
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    questions: Mapped[list["Question"]] = relationship(back_populates="paper")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    paper_id: Mapped[int | None] = mapped_column(ForeignKey("question_papers.id", ondelete="SET NULL"), nullable=True, index=True)
    class_level: Mapped[int] = mapped_column(Integer, default=12, nullable=False, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)

    question_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True
    )  # mcq | short | descriptive | numerical | case_based
    marks: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # 1, 2, 3, 4, 5
    difficulty: Mapped[str] = mapped_column(String(20), default="medium", nullable=False, index=True)  # easy | medium | hard
    academic_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    case_passage: Mapped[str | None] = mapped_column(Text, nullable=True)
    formula_hint: Mapped[str | None] = mapped_column(String(300), nullable=True)
    has_diagram_or_equation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Verification & governance
    status: Mapped[str] = mapped_column(
        String(30), default="pending_review", nullable=False, index=True
    )  # pending_review | approved | rejected | archived
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id", ondelete="SET NULL"), nullable=True)
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Answer-key provenance & caching (OFFICIAL | AI_GENERATED | ADMIN_VERIFIED | PENDING_REVIEW | NONE)
    answer_key_source: Mapped[str] = mapped_column(String(30), default="NONE", nullable=False, index=True)
    answer_key_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_key_reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_key_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    answer_key_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    answer_key_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    paper: Mapped["QuestionPaper | None"] = relationship(back_populates="questions")
    options: Mapped[list["QuestionOption"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionOption.option_label"
    )
    marking_scheme: Mapped["MarkingScheme | None"] = relationship(
        back_populates="question", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_question_filter", "subject_id", "chapter_id", "marks", "difficulty", "status"),
    )


class QuestionOption(Base):
    __tablename__ = "question_options"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    option_label: Mapped[str] = mapped_column(String(4), nullable=False)  # A, B, C, D
    option_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    question: Mapped["Question"] = relationship(back_populates="options")


class MarkingScheme(Base):
    __tablename__ = "marking_schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), unique=True, nullable=False)
    official_answer: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    partial_credit_allowed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    required_terminology: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    common_incorrect_statements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    scheme_source: Mapped[str] = mapped_column(
        String(30), default="OFFICIAL", nullable=False
    )  # OFFICIAL | AI_GENERATED | ADMIN_VERIFIED | PENDING_REVIEW
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(80), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    question: Mapped["Question"] = relationship(back_populates="marking_scheme")
    points: Mapped[list["MarkingPoint"]] = relationship(
        back_populates="marking_scheme", cascade="all, delete-orphan", order_by="MarkingPoint.point_order"
    )


class MarkingPoint(Base):
    __tablename__ = "marking_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    marking_scheme_id: Mapped[int] = mapped_column(
        ForeignKey("marking_schemes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    point_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    marks_allocated: Mapped[float] = mapped_column(Float, nullable=False)
    accepted_alternatives: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    penalty_if_contradicted: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    concept_key: Mapped[str | None] = mapped_column(String(80), nullable=True)  # prevents double-counting

    marking_scheme: Mapped["MarkingScheme"] = relationship(back_populates="points")
