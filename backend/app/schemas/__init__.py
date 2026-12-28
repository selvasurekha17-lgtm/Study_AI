"""Pydantic v2 request and response schemas."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---- Auth ----
class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    is_minor_consent_acknowledged: bool = True

    @field_validator("password")
    @classmethod
    def check_strength(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must contain both letters and numbers.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    remember_me: bool = False


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    target_year: int | None = Field(default=None, ge=2025, le=2035)
    target_percentage: int | None = Field(default=None, ge=40, le=100)
    daily_study_minutes: int | None = Field(default=None, ge=15, le=600)
    privacy_hide_email: bool | None = None
    reduced_motion: bool | None = None
    bio: str | None = Field(default=None, max_length=400)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- Tests ----
class GenerateTestRequest(BaseModel):
    subject_id: int
    selection_mode: str = "full_syllabus"  # full_syllabus | chapter | topic | pyq | custom
    chapter_id: int | None = None
    topic_id: int | None = None
    attempt_mode: str = "fresh"  # fresh | revision
    difficulty: str = "mixed"  # easy | medium | hard | mixed
    question_types: list[str] = Field(default_factory=list)
    marks_filter: list[int] = Field(default_factory=list)
    num_questions: int = Field(default=5, ge=1, le=35)
    target_total_marks: int | None = Field(default=None, ge=1, le=100)
    is_timed: bool = True
    duration_minutes: int | None = Field(default=None, ge=1, le=240)
    title: str | None = Field(default=None, max_length=200)


class SaveAnswerRequest(BaseModel):
    question_id: int
    test_question_id: int | None = None
    answer_mode: str = "typed"  # mcq | typed | handwritten | hybrid
    selected_option_id: int | None = None
    selected_option_label: str | None = Field(default=None, max_length=4)
    selected_option_text: str | None = None
    typed_answer: str | None = None
    ocr_verified_text: str | None = None
    is_flagged_for_review: bool = False
    time_spent_seconds: int = Field(default=0, ge=0)


class VerifyOCRRequest(BaseModel):
    ocr_verified_text: str


class SubmitTestRequest(BaseModel):
    time_taken_seconds: int = Field(default=0, ge=0)
    answers: list[SaveAnswerRequest] | None = None


# ---- Games ----
class StartGameRequest(BaseModel):
    subject_id: int
    difficulty: int = Field(default=1, ge=1, le=3)


class StartBrainBreakRequest(BaseModel):
    difficulty: int = Field(default=0, ge=0, le=3)
    target_questions: int = Field(default=10, ge=5, le=20)
    category: str | None = Field(default=None, max_length=40)


class GameAnswerRequest(BaseModel):
    item_id: int
    answer: str


# ---- Admin ----
class AdminSubjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    code: str = Field(min_length=1, max_length=20)
    description: str = ""
    accent_color: str = "#3b82f6"
    icon_name: str = "BookOpen"
    game_name: str = "Concept Recall"
    max_board_marks: int = Field(default=70, ge=10, le=100)


class AdminChapterCreate(BaseModel):
    subject_id: int
    name: str = Field(min_length=2, max_length=160)
    chapter_number: int = Field(default=1, ge=1, le=50)
    description: str = ""
    weightage_marks: int = Field(default=5, ge=1, le=40)


class AdminQuestionOptionIn(BaseModel):
    option_label: str = Field(min_length=1, max_length=4)
    option_text: str
    is_correct: bool = False


class AdminMarkingPointIn(BaseModel):
    description: str
    marks_allocated: float = Field(gt=0, le=10)
    accepted_alternatives: list[str] = Field(default_factory=list)
    required_keywords: list[str] = Field(default_factory=list)
    concept_key: str | None = None


class AdminQuestionUpdate(BaseModel):
    question_text: str | None = None
    subject_id: int | None = None
    chapter_id: int | None = None
    topic_id: int | None = None
    question_type: str | None = None
    marks: int | None = Field(default=None, ge=1, le=5)
    difficulty: str | None = None
    academic_year: int | None = None
    status: str | None = None  # pending_review | approved | rejected | archived
    official_answer: str | None = None
    explanation: str | None = None
    options: list[AdminQuestionOptionIn] | None = None
    marking_points: list[AdminMarkingPointIn] | None = None


class AdminReviewEvaluationRequest(BaseModel):
    awarded_marks: float = Field(ge=0)
    explanation: str = ""
