export interface UserProfile {
  class_level: number;
  board: string;
  target_year: number;
  target_percentage: number;
  daily_study_minutes: number;
  current_streak_days: number;
  longest_streak_days: number;
  total_xp: number;
  privacy_hide_email: boolean;
  reduced_motion: boolean;
  bio: string;
}

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: "student" | "admin";
  is_active: boolean;
  created_at?: string;
  profile?: UserProfile;
}

export interface Subject {
  id: number;
  name: string;
  slug: string;
  code: string;
  class_level: number;
  description: string;
  accent_color: string;
  icon_name: string;
  game_name: string;
  max_board_marks?: number;
  chapters_count?: number;
  available_questions: number;
  verified_cbse_questions?: number;
  demo_questions?: number;
  attempted_questions?: number;
  fresh_questions_remaining?: number;
  min_questions_required?: number;
  repetition_allowed?: boolean;
  can_start_fresh_test?: boolean;
  can_start_revision_test?: boolean;
  completion_percentage?: number;
  previous_performance?: number | null;
  tests_count?: number;
}

export interface ChapterItem {
  id: number;
  name: string;
  chapter_number: number;
  description: string;
  weightage_marks: number;
  question_count: number;
  fresh_question_count: number;
  topics: { id: number; name: string; question_count: number }[];
}

export interface AnswerImageMeta {
  id: number;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  ocr_engine_used: string | null;
  ocr_extracted_text: string | null;
  ocr_confidence: number | null;
  ocr_status: string;
  page_count?: number;
  warnings?: string[];
  fallback_reason?: string | null;
  message?: string;
  preprocessing_notes?: Record<string, unknown> | null;
  preview_url: string;
}

export interface ExamQuestion {
  id: number;
  test_question_id?: number;
  order_index: number;
  question_text: string;
  question_type: "mcq" | "short" | "descriptive" | "numerical" | "case_based";
  marks: number;
  difficulty: string;
  chapter_name: string;
  academic_year: number | null;
  source_reference: string;
  case_passage: string | null;
  is_demo: boolean;
  has_diagram_or_equation: boolean;
  options: { id?: number; option_label: string; option_text: string }[];
  saved_answer: {
    id: number;
    answer_mode: string;
    selected_option_label: string | null;
    typed_answer: string | null;
    ocr_verified_text: string | null;
    is_flagged_for_review: boolean;
    images: AnswerImageMeta[];
  } | null;
}

export interface ExamSession {
  id: number;
  title: string;
  subject_id: number;
  subject_name: string;
  status: string;
  attempt_mode: string;
  is_timed: boolean;
  duration_seconds: number | null;
  total_marks: number;
  started_at: string | null;
  questions: ExamQuestion[];
}

export interface MotivationalTier {
  range_label: string;
  message: string;
  celebration_level: "gentle" | "progress" | "rising_stars" | "trophy" | "grand_celebration";
}

export interface TestResultReviewItem {
  question_id: number;
  test_question_id?: number;
  order_index: number;
  question_text: string;
  question_type: string;
  chapter_name: string;
  marks: number;
  is_demo: boolean;
  student_answer: string;
  expected_answer: string;
  awarded_marks: number;
  max_marks: number;
  is_correct: boolean;
  confidence: number;
  needs_manual_review: boolean;
  review_reason: string | null;
  evaluation_method: string;
  evaluation_source_label?: string;
  answer_key_source?: "OFFICIAL" | "AI_GENERATED" | "ADMIN_VERIFIED" | "PENDING_REVIEW" | "NONE" | string;
  answer_key_confidence?: number | null;
  provider_used?: string;
  correct_points_identified?: string[];
  missing_points?: string[];
  incorrect_concepts: string[];
  explanation: string;
  point_results: {
    description: string;
    max_marks: number;
    awarded_marks: number;
    achieved: boolean;
    feedback: string;
  }[];
}

export interface AIStatusSummary {
  configured: boolean;
  provider: string;
  model: string;
  required_env_var?: string;
  status: string;
  message: string;
}

export interface TestResults {
  test_id: number;
  title: string;
  subject_id: number;
  subject_name: string;
  attempt_mode: string;
  obtained_marks: number;
  total_marks: number;
  percentage: number;
  previous_percentage: number | null;
  improvement_delta: number | null;
  correct_mcq_count: number;
  incorrect_mcq_count: number;
  unanswered_mcq_count?: number;
  pending_review_mcq_count?: number;
  descriptive_marks_obtained: number;
  descriptive_marks_total: number;
  time_taken_seconds: number;
  submitted_at: string | null;
  motivational_tier: MotivationalTier;
  ai_status?: AIStatusSummary;
  chapter_performance: { chapter_name: string; obtained: number; max: number; percentage: number }[];
  questions: TestResultReviewItem[];
}

export interface DashboardSummary {
  total_tests_attended: number;
  average_score: number;
  highest_score: number;
  current_streak_days: number;
  total_xp: number;
  overall_progress_pct: number;
  questions_attempted: number;
  total_questions_available: number;
  recent_tests: {
    id: number;
    title: string;
    subject_id: number;
    subject_name: string;
    obtained_marks: number;
    total_marks: number;
    percentage: number;
    submitted_at: string | null;
    attempt_mode: string;
  }[];
  subject_performance: {
    subject_id: number;
    subject_name: string;
    average_percentage: number;
    highest_percentage: number;
    tests_count: number;
    improvement_percentage: number | null;
    accent_color: string;
  }[];
  weakest_subjects: { subject_id: number; subject_name: string; average_percentage: number; accent_color: string }[];
  strongest_subjects: { subject_id: number; subject_name: string; average_percentage: number; accent_color: string }[];
  recommended_next_test: { subject_id: number; subject_name: string; reason: string; attempt_mode: string } | null;
}

export interface GameHubStatus {
  subject_id: number;
  subject_name: string;
  game_name: string;
  accent_color: string;
  available_items: number;
  unseen_items?: number;
  difficulty_counts?: { easy: number; medium: number; hard: number };
  is_locked: boolean;
  cooldown_remaining_seconds: number;
  cooldown_until: string | null;
  active_session_id: number | null;
  active_remaining_seconds: number;
  session_duration_seconds: number;
  cooldown_duration_seconds: number;
}

export interface AchievementItem {
  id: number;
  code: string;
  title: string;
  description: string;
  category: string;
  rarity: string;
  xp_reward: number;
  icon_name: string;
  unlocked: boolean;
  unlocked_at: string | null;
}
