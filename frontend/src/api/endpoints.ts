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
  login: (email: string, password: string, remember_me = false) =>
    apiRequest<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, remember_me }),
    }),
  refreshSession: () =>
    apiRequest<{ access_token: string; remember_me: boolean; user: User }>("/auth/refresh", {
      method: "POST",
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
  startGame: (subject_id: number, difficulty = 1) =>
    apiRequest<any>("/games/start", {
      method: "POST",
      body: JSON.stringify({ subject_id, difficulty }),
    }),
  answerGame: (sessionId: number, item_id: number, answer: string) =>
    apiRequest<any>(`/games/${sessionId}/answer`, {
      method: "POST",
      body: JSON.stringify({ item_id, answer }),
    }),
  finishGame: (sessionId: number) =>
    apiRequest<any>(`/games/${sessionId}/finish`, { method: "POST" }),

  // Brain Break - Fun Zone
  getBrainBreakHub: () => apiRequest<any>("/games/brain-break/hub"),
  startBrainBreak: (payload: { difficulty?: number; target_questions?: number; category?: string | null }) =>
    apiRequest<any>("/games/brain-break/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  answerBrainBreak: (sessionId: number, item_id: number, answer: string) =>
    apiRequest<any>(`/games/brain-break/${sessionId}/answer`, {
      method: "POST",
      body: JSON.stringify({ item_id, answer }),
    }),

  // Lottie Buddy1 Chatbot
  chatbotMeta: () => apiRequest<any>("/chatbot/meta"),
  chatbotConversations: () => apiRequest<any[]>("/chatbot/conversations"),
  chatbotGetConversation: (id: number) => apiRequest<any>(`/chatbot/conversations/${id}`),
  chatbotCreateConversation: (payload: { title?: string; subject_name?: string | null }) =>
    apiRequest<any>("/chatbot/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  chatbotDeleteConversation: (id: number) =>
    apiRequest<any>(`/chatbot/conversations/${id}`, { method: "DELETE" }),
  chatbotSendMessage: (payload: {
    message: string;
    conversation_id?: number | null;
    subject_name?: string | null;
  }) =>
    apiRequest<any>("/chatbot/message", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Student Reviews
  myReviews: () => apiRequest<any[]>("/reviews/mine"),
  submitReview: (payload: {
    rating: number;
    category: string;
    subject_name?: string | null;
    comment: string;
  }) =>
    apiRequest<any>("/reviews", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Student Question Paper Contributions & Approved Repository
  submitQuestionPaper: (formData: FormData) =>
    apiRequest<any>("/question-papers/submit", { method: "POST", body: formData }),
  myQuestionPaperSubmissions: () => apiRequest<any[]>("/question-papers/my-submissions"),
  listApprovedRepository: (filters?: {
    subject_id?: number;
    academic_year?: number;
    exam_type?: string;
  }) => {
    const p = new URLSearchParams();
    if (filters?.subject_id) p.set("subject_id", String(filters.subject_id));
    if (filters?.academic_year) p.set("academic_year", String(filters.academic_year));
    if (filters?.exam_type) p.set("exam_type", filters.exam_type);
    const qs = p.toString();
    return apiRequest<any[]>(`/question-papers/repository${qs ? `?${qs}` : ""}`);
  },

  // Persistent In-App Notifications
  getNotifications: (limit = 25) => apiRequest<any[]>(`/notifications?limit=${limit}`),
  getUnreadNotificationsCount: () =>
    apiRequest<{ unread_count: number }>("/notifications/unread-count"),
  markNotificationRead: (id: number) =>
    apiRequest<any>(`/notifications/${id}/read`, { method: "POST" }),
  markAllNotificationsRead: () =>
    apiRequest<any>("/notifications/read-all", { method: "POST" }),

  // Admin Question Paper Approvals
  adminPendingPaperSubmissions: (statusFilter = "pending_review") =>
    apiRequest<{ pending_count: number; submissions: any[] }>(
      `/admin/question-papers/pending?status_filter=${encodeURIComponent(statusFilter)}`
    ),
  adminGetPaperSubmission: (id: number) =>
    apiRequest<any>(`/admin/question-papers/${id}`),
  adminApprovePaperSubmission: (id: number) =>
    apiRequest<any>(`/admin/question-papers/${id}/approve`, { method: "POST" }),
  adminRejectPaperSubmission: (id: number, rejection_reason: string) =>
    apiRequest<any>(`/admin/question-papers/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ rejection_reason }),
    }),

  // Version History & Syllabus Monitoring
  currentVersion: () => apiRequest<any>("/versions/current"),
  adminAppVersions: () => apiRequest<any>("/versions/app"),
  adminLottieVersions: () => apiRequest<any>("/versions/lottie-buddy"),
  adminUploadLottieAsset: (formData: FormData) =>
    apiRequest<any>("/versions/lottie-buddy/upload", { method: "POST", body: formData }),
  adminSyllabusVersions: () => apiRequest<any>("/versions/syllabus"),
  adminCheckSyllabus: (academicSession = "all") =>
    apiRequest<any>(`/versions/syllabus/check?academic_session=${encodeURIComponent(academicSession)}`, {
      method: "POST",
    }),

  // Admin
  adminOverview: () => apiRequest<any>("/admin/overview"),
  adminStudents: (search?: string) => {
    const qs = search && search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    return apiRequest<any[]>(`/admin/students${qs}`);
  },
  adminSetStudentStatus: (studentId: number, is_active: boolean) =>
    apiRequest<any>(`/admin/students/${studentId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active }),
    }),
  adminAuditLogs: (limit = 100) => apiRequest<any[]>(`/admin/audit-logs?limit=${limit}`),
  adminActivity: () => apiRequest<any>("/admin/activity"),
  adminPerformanceAnalytics: () => apiRequest<any>("/admin/performance-analytics"),
  adminGameAnalytics: () => apiRequest<any>("/admin/game-analytics"),
  adminReviews: () => apiRequest<any>("/admin/reviews"),
  adminUpdateReview: (id: number, payload: { admin_reply?: string; is_flagged?: boolean }) =>
    apiRequest<any>(`/admin/reviews/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminDeleteReview: (id: number) =>
    apiRequest<any>(`/admin/reviews/${id}`, { method: "DELETE" }),
  adminChatbotAnalytics: () => apiRequest<any>("/admin/chatbot-analytics"),
  adminSystemMonitoring: () => apiRequest<any>("/admin/system-monitoring"),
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
