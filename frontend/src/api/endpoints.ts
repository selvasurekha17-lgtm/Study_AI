import { apiRequest } from "./client";
import type {
  AchievementItem,
  AnswerImageMeta,
  ChapterItem,
  DashboardSummary,
  ExamSession,
  GameHubStatus,
  Subject,
  TestResults,
  User,
} from "../types";

export const api = {
  // Auth
  login: (email: string, password: string) =>
    apiRequest<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    is_minor_consent_acknowledged?: boolean;
  }) =>
    apiRequest<{ access_token: string; user: User }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logout: () => apiRequest<{ message: string }>("/auth/logout", { method: "POST" }),
  me: () => apiRequest<User>("/auth/me"),
  updateProfile: (payload: Record<string, unknown>) =>
    apiRequest<User>("/auth/profile", { method: "PUT", body: JSON.stringify(payload) }),
  forgotPassword: (email: string) =>
    apiRequest<{ message: string; dev_reset_token?: string; note?: string }>(
      "/auth/forgot-password",
      { method: "POST", body: JSON.stringify({ email }) }
    ),
  resetPassword: (payload: { token: string; new_password: string; confirm_password: string }) =>
    apiRequest<{ message: string }>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Subjects & Curriculum (Class 12 only)
  getPublicSubjects: () => apiRequest<Subject[]>("/subjects/public"),
  getSubjects: () => apiRequest<Subject[]>("/subjects"),
  getCurriculum: (subjectId: number) =>
    apiRequest<{ subject: Subject; chapters: ChapterItem[] }>(`/subjects/${subjectId}/curriculum`),

  // Tests
  generateTest: (payload: {
    subject_id: number;
    selection_mode: string;
    chapter_id?: number | null;
    topic_id?: number | null;
    attempt_mode: "fresh" | "revision";
    difficulty: string;
    question_types: string[];
    marks_filter: number[];
    num_questions: number;
    target_total_marks?: number | null;
    is_timed: boolean;
    duration_minutes?: number | null;
  }) =>
    apiRequest<{ id: number; title: string; total_marks: number; status: string }>("/tests/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listTests: () => apiRequest<any[]>("/tests"),
  getTestSession: (testId: number) => apiRequest<ExamSession>(`/tests/${testId}`),
  saveAnswer: (
    testId: number,
    payload: {
      question_id: number;
      test_question_id?: number;
      answer_mode: string;
      selected_option_id?: number | null;
      selected_option_label?: string | null;
      selected_option_text?: string | null;
      typed_answer?: string | null;
      ocr_verified_text?: string | null;
      is_flagged_for_review?: boolean;
      time_spent_seconds?: number;
    }
  ) =>
    apiRequest<{ answer_id: number; saved_at: string }>(`/tests/${testId}/answers`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  uploadHandwritten: (testId: number, questionId: number, file: File, testQuestionId?: number) => {
    const fd = new FormData();
    fd.append("file", file);
    const qs = testQuestionId ? `?test_question_id=${testQuestionId}` : "";
    return apiRequest<AnswerImageMeta>(
      `/tests/${testId}/questions/${questionId}/upload-handwritten${qs}`,
      { method: "POST", body: fd }
    );
  },
  verifyOcr: (imageId: number, ocr_verified_text: string) =>
    apiRequest<{ message: string; ocr_verified_text: string }>(
      `/tests/answer-images/${imageId}/verify-ocr`,
      { method: "PUT", body: JSON.stringify({ ocr_verified_text }) }
    ),
  deleteAnswerImage: (imageId: number) =>
    apiRequest<{ message: string }>(`/tests/answer-images/${imageId}`, { method: "DELETE" }),
  submitTest: (testId: number, time_taken_seconds: number, answers?: any[]) =>
    apiRequest<{
      test_id: number;
      percentage: number;
      obtained_marks: number;
      total_marks: number;
      correct_mcq_count?: number;
      incorrect_mcq_count?: number;
      unanswered_mcq_count?: number;
      pending_review_mcq_count?: number;
      newly_unlocked_achievements: string[];
    }>(`/tests/${testId}/submit`, {
      method: "POST",
      body: JSON.stringify({ time_taken_seconds, answers }),
    }),
  getTestResults: (testId: number) => apiRequest<TestResults>(`/tests/${testId}/results`),

  // Analytics & Recommendations
  getDashboard: () => apiRequest<DashboardSummary>("/analytics/dashboard"),
  getPerformance: () => apiRequest<any>("/analytics/performance"),
  getRecommendations: () => apiRequest<any[]>("/analytics/recommendations"),
  refreshRecommendations: () =>
    apiRequest<any[]>("/analytics/recommendations/refresh", { method: "POST" }),
  toggleRecommendation: (recId: number) =>
    apiRequest<{ id: number; is_completed: boolean }>(
      `/analytics/recommendations/${recId}/toggle`,
      { method: "PATCH" }
    ),

  // Games
  getGamesHub: () =>
    apiRequest<{ games: GameHubStatus[]; history: any[]; achievements: AchievementItem[] }>(
      "/games/hub"
    ),
  startGame: (subject_id: number) =>
    apiRequest<any>("/games/start", { method: "POST", body: JSON.stringify({ subject_id }) }),
  answerGame: (sessionId: number, item_id: number, answer: string) =>
    apiRequest<any>(`/games/${sessionId}/answer`, {
      method: "POST",
      body: JSON.stringify({ item_id, answer }),
    }),
  finishGame: (sessionId: number) =>
    apiRequest<any>(`/games/${sessionId}/finish`, { method: "POST" }),

  // Admin
  adminOverview: () => apiRequest<any>("/admin/overview"),
  adminStudents: () => apiRequest<any[]>("/admin/students"),
  adminPapers: () => apiRequest<any[]>("/admin/papers"),
  adminQuestions: (statusFilter?: string, subjectId?: number) => {
    const params = new URLSearchParams();
    if (statusFilter) params.set("status_filter", statusFilter);
    if (subjectId) params.set("subject_id", String(subjectId));
    const qs = params.toString();
    return apiRequest<any[]>(`/admin/questions${qs ? `?${qs}` : ""}`);
  },
  adminUpdateQuestion: (id: number, payload: Record<string, unknown>) =>
    apiRequest<any>(`/admin/questions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminUploadPdf: (formData: FormData) =>
    apiRequest<any>("/admin/papers/upload-pdf", { method: "POST", body: formData }),
  adminImportDataDir: () =>
    apiRequest<any>("/admin/papers/import-data-dir", { method: "POST" }),
  adminFlaggedEvaluations: () => apiRequest<any[]>("/admin/flagged-evaluations"),
  adminResolveEvaluation: (id: number, awarded_marks: number, explanation: string) =>
    apiRequest<any>(`/admin/flagged-evaluations/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify({ awarded_marks, explanation }),
    }),
  adminCreateChapter: (payload: {
    subject_id: number;
    name: string;
    chapter_number: number;
    weightage_marks: number;
    description?: string;
  }) => apiRequest<any>("/admin/chapters", { method: "POST", body: JSON.stringify(payload) }),
};
