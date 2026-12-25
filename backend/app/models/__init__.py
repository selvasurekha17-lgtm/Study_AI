"""Export all ORM models so Alembic and SQLAlchemy metadata discover every table."""

from app.models.analytics import QuestionHistory, StudentPerformance, StudyRecommendation
from app.models.curriculum import Chapter, Subject, Topic
from app.models.evaluation import Evaluation, EvaluationPoint
from app.models.exam import AnswerImage, StudentAnswer, Test, TestQuestion
from app.models.game import Achievement, GameItem, GameSession, StudentAchievement
from app.models.question import (
    MarkingPoint,
    MarkingScheme,
    Question,
    QuestionOption,
    QuestionPaper,
)
from app.models.user import AuditLog, PasswordResetToken, StudentProfile, User, UserRole

__all__ = [
    "User",
    "UserRole",
    "StudentProfile",
    "PasswordResetToken",
    "AuditLog",
    "Subject",
    "Chapter",
    "Topic",
    "QuestionPaper",
    "Question",
    "QuestionOption",
    "MarkingScheme",
    "MarkingPoint",
    "Test",
    "TestQuestion",
    "StudentAnswer",
    "AnswerImage",
    "Evaluation",
    "EvaluationPoint",
    "QuestionHistory",
    "StudentPerformance",
    "StudyRecommendation",
    "GameItem",
    "GameSession",
    "Achievement",
    "StudentAchievement",
]
