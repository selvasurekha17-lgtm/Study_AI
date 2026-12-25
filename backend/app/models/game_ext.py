"""Extended game uniqueness tracking and standalone Brain Break - Fun Zone models."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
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


class GameItemMeta(Base):
    __tablename__ = "game_item_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_item_id: Mapped[int] = mapped_column(
        ForeignKey("game_items.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    question_format: Mapped[str] = mapped_column(String(30), default="mcq", nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="curated", nullable=False)  # curated | gemini
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class StudentGameItemSeen(Base):
    __tablename__ = "student_game_item_seen"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    game_item_id: Mapped[int] = mapped_column(
        ForeignKey("game_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="SET NULL"), nullable=True
    )
    seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        UniqueConstraint("student_id", "game_item_id", name="uq_student_game_item_seen"),
        Index("ix_game_seen_student_time", "student_id", "seen_at"),
    )


class BrainBreakItem(Base):
    __tablename__ = "brain_break_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # logic | pattern | memory | number_shape | riddle | spatial | observation | trivia | creative
    question_format: Mapped[str] = mapped_column(
        String(30), default="mcq", nullable=False
    )  # mcq | true_false | fill_blank | riddle
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True)  # 1, 2, 3
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="curated", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class BrainBreakSession(Base):
    __tablename__ = "brain_break_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    difficulty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0=mixed, 1=easy, 2=medium, 3=hard
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False, index=True)
    target_questions: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    xp_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    questions_answered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    served_item_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StudentBrainBreakSeen(Base):
    __tablename__ = "student_brain_break_seen"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("brain_break_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    __table_args__ = (
        UniqueConstraint("student_id", "item_id", name="uq_student_brain_break_seen"),
    )
