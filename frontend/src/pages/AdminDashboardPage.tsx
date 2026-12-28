import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Database,
  ExternalLink,
  FileCheck2,
  FileUp,
  MessageSquare,
  Plus,
  RefreshCw,
  ScrollText,
  Search,
  Server,
  Sparkles,
  Star,
  Users,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AdminShell } from "../components/layout/AdminShell";
import { api } from "../api/endpoints";
import { fetchAuthorizedBlobUrl } from "../api/client";
import { useToast } from "../context/ToastContext";
import type { ChapterItem, Subject } from "../types";

type AdminTab =
  | "overview"
  | "students"
  | "activity"
  | "performance"
  | "games"
  | "reviews"
  | "syllabus"
  | "lottie"
  | "chatbot"
  | "system"
  | "audit"
  | "pdf"
  | "approvals"
  | "questions"
  | "flagged"
  | "curriculum";

export const AdminDashboardPage: React.FC = () => {
  const toast = useToast();

  const [tab, setTab] = useState<AdminTab>("overview");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Core data
  const [overview, setOverview] = useState<any>(null);
  const [students, setStudents] = useState<any[]>([]);
  const [studentSearch, setStudentSearch] = useState("");
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [approvalsData, setApprovalsData] = useState<{ pending_count: number; submissions: any[] }>({
    pending_count: 0,
    submissions: [],
  });
  const [approvalFilter, setApprovalFilter] = useState("pending_review");
  const [inspectSub, setInspectSub] = useState<any>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [papers, setPapers] = useState<any[]>([]);
  const [questions, setQuestions] = useState<any[]>([]);
  const [flagged, setFlagged] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<ChapterItem[]>([]);

  // Extended monitoring data
  const [activity, setActivity] = useState<any>(null);
  const [perf, setPerf] = useState<any>(null);
  const [gameStats, setGameStats] = useState<any>(null);
  const [reviewsData, setReviewsData] = useState<any>(null);
  const [reviewCatFilter, setReviewCatFilter] = useState("all");
  const [reviewRatingFilter, setReviewRatingFilter] = useState("all");
  const [syllabusData, setSyllabusData] = useState<any>(null);
  const [lottieData, setLottieData] = useState<any>(null);
  const [chatbotStats, setChatbotStats] = useState<any>(null);
  const [sysMon, setSysMon] = useState<any>(null);
  const [appVerData, setAppVerData] = useState<any>(null);

  // Forms
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pdfTitle, setPdfTitle] = useState("");
  const [pdfSubjectId, setPdfSubjectId] = useState<number>(0);
  const [pdfChapterId, setPdfChapterId] = useState<number>(0);
  const [pdfYear, setPdfYear] = useState(2024);
  const [pdfRef, setPdfRef] = useState("");
  const [uploading, setUploading] = useState(false);
  const [importingDir, setImportingDir] = useState(false);

  const [chapSubjId, setChapSubjId] = useState<number>(0);
  const [chapName, setChapName] = useState("");
  const [chapNum, setChapNum] = useState(1);
  const [chapWeight, setChapWeight] = useState(6);

  const [checkingSyllabus, setCheckingSyllabus] = useState(false);
  const [lottieFile, setLottieFile] = useState<File | null>(null);
  const [lottieVersion, setLottieVersion] = useState("");
  const [lottieDesc, setLottieDesc] = useState("");
  const [uploadingLottie, setUploadingLottie] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [
        ov,
        stu,
        pap,
        qs,
        fl,
        subjs,
        act,
        pf,
        gs,
        rev,
        syl,
        lot,
        cb,
        sys,
        appv,
        logs,
        appr,
      ] = await Promise.all([
        api.adminOverview(),
        api.adminStudents(),
        api.adminPapers(),
        api.adminQuestions(),
        api.adminFlaggedEvaluations(),
        api.getSubjects(),
        api.adminActivity(),
        api.adminPerformanceAnalytics(),
        api.adminGameAnalytics(),
        api.adminReviews(),
        api.adminSyllabusVersions(),
        api.adminLottieVersions(),
        api.adminChatbotAnalytics(),
        api.adminSystemMonitoring(),
        api.adminAppVersions(),
        api.adminAuditLogs(100),
        api.adminPendingPaperSubmissions(approvalFilter),
      ]);
      setOverview(ov);
      setStudents(stu);
      setPapers(pap);
      setQuestions(qs);
      setFlagged(fl);
      setSubjects(subjs);
      setActivity(act);
      setPerf(pf);
      setGameStats(gs);
      setReviewsData(rev);
      setSyllabusData(syl);
      setLottieData(lot);
      setChatbotStats(cb);
      setSysMon(sys);
      setAppVerData(appv);
      setAuditLogs(logs);
      setApprovalsData(appr);
      if (subjs.length > 0 && !pdfSubjectId) {
        setPdfSubjectId(subjs[0].id);
        setChapSubjId(subjs[0].id);
      }
    } catch (err: any) {
      const msg = err.message || "Admin data failed to load.";
      setLoadError(msg);
      toast.push(msg, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  useEffect(() => {
    if (!pdfSubjectId) return;
    api.getCurriculum(pdfSubjectId).then((res) => {
      setChapters(res.chapters);
      if (res.chapters.length > 0) setPdfChapterId(res.chapters[0].id);
    });
  }, [pdfSubjectId]);

  const handleUploadPdf = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pdfFile || !pdfSubjectId || !pdfChapterId) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", pdfFile);
      fd.append("title", pdfTitle);
      fd.append("subject_id", String(pdfSubjectId));
      fd.append("default_chapter_id", String(pdfChapterId));
      fd.append("academic_year", String(pdfYear));
      fd.append("paper_type", "previous_year");
      fd.append("source_reference", pdfRef);
      const res = await api.adminUploadPdf(fd);
      toast.push(
        `Extracted ${res.questions_extracted} question(s) (${res.duplicates_flagged} duplicate flagged).`,
        "success"
      );
      setPdfFile(null);
      setPdfTitle("");
      setPdfRef("");
      await loadAll();
      setTab("questions");
    } catch (err: any) {
      toast.push(err.message || "PDF processing failed.", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleImportDataDir = async () => {
    setImportingDir(true);
    try {
      const res = await api.adminImportDataDir();
      toast.push(
        `Processed ${res.papers_processed} CBSE paper(s): added ${res.questions_added_verified} verified question(s), skipped ${res.questions_skipped_duplicate} duplicate(s).`,
        "success"
      );
      await loadAll();
    } catch (err: any) {
      toast.push(err.message || "Batch import failed.", "error");
    } finally {
      setImportingDir(false);
    }
  };

  const handleModerateQuestion = async (id: number, status: string) => {
    try {
      await api.adminUpdateQuestion(id, { status });
      toast.push(`Question #${id} marked as ${status}.`, "success");
      await loadAll();
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleResolveFlagged = async (evId: number, maxMarks: number) => {
    const val = window.prompt(
      `Enter teacher-reviewed marks (0 to ${maxMarks}):`,
      String(maxMarks / 2)
    );
    if (val === null) return;
    const num = Number(val);
    if (Number.isNaN(num) || num < 0 || num > maxMarks) {
      toast.push("Invalid marks value.", "error");
      return;
    }
    try {
      await api.adminResolveEvaluation(evId, num, "Reviewed and finalised by administrator.");
      toast.push("Flagged evaluation resolved.", "success");
      await loadAll();
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleAddChapter = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.adminCreateChapter({
        subject_id: chapSubjId,
        name: chapName,
        chapter_number: chapNum,
        weightage_marks: chapWeight,
      });
      toast.push("Chapter added to Class 12 curriculum.", "success");
      setChapName("");
      await loadAll();
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleReplyReview = async (reviewId: number) => {
    const reply = window.prompt("Enter admin reply to student review:");
    if (reply === null) return;
    try {
      await api.adminUpdateReview(reviewId, { admin_reply: reply });
      toast.push("Reply saved.", "success");
      const rev = await api.adminReviews();
      setReviewsData(rev);
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleDeleteReview = async (reviewId: number) => {
    if (!window.confirm("Delete this review permanently?")) return;
    try {
      await api.adminDeleteReview(reviewId);
      toast.push("Review removed.", "success");
      const rev = await api.adminReviews();
      setReviewsData(rev);
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleToggleFlagReview = async (reviewId: number, currentFlag: boolean) => {
    try {
      await api.adminUpdateReview(reviewId, { is_flagged: !currentFlag });
      toast.push(!currentFlag ? "Review flagged." : "Review unflagged.", "success");
      const rev = await api.adminReviews();
      setReviewsData(rev);
    } catch (err: any) {
      toast.push(err.message, "error");
    }
  };

  const handleCheckSyllabus = async (session = "all") => {
    setCheckingSyllabus(true);
    try {
      const res = await api.adminCheckSyllabus(session);
      toast.push(
        res.extraction_errors
          ? `Check completed with error: ${res.extraction_errors}`
          : session === "all"
          ? "Checked 2025-26 & 2026-27 official CBSE syllabus sources."
          : `Syllabus check complete: ${res.update_status} (v${res.version_number}).`,
        res.extraction_errors ? "error" : "success"
      );
      const syl = await api.adminSyllabusVersions();
      setSyllabusData(syl);
    } catch (err: any) {
      toast.push(err.message || "Syllabus check failed.", "error");
    } finally {
      setCheckingSyllabus(false);
    }
  };

  const handleUploadLottie = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lottieFile) return;
    setUploadingLottie(true);
    try {
      const fd = new FormData();
      fd.append("file", lottieFile);
      fd.append("version_number", lottieVersion);
      fd.append("component_name", "LottieBuddy.tsx");
      fd.append("update_description", lottieDesc);
      const res = await api.adminUploadLottieAsset(fd);
      toast.push(`Lottie Buddy1 updated to version ${res.version_number}.`, "success");
      setLottieFile(null);
      setLottieVersion("");
      setLottieDesc("");
      const lot = await api.adminLottieVersions();
      setLottieData(lot);
    } catch (err: any) {
      toast.push(err.message || "Upload failed.", "error");
    } finally {
      setUploadingLottie(false);
    }
  };

  const handleToggleStudentStatus = async (studentId: number, currentActive: boolean) => {
    const actionLabel = currentActive ? "deactivate" : "activate";
    if (!window.confirm(`Are you sure you want to ${actionLabel} this student account?`)) return;
    try {
      await api.adminSetStudentStatus(studentId, !currentActive);
      toast.push(`Student account ${!currentActive ? "activated" : "deactivated"}.`, "success");
      const [stu, ov, logs] = await Promise.all([
        api.adminStudents(studentSearch),
        api.adminOverview(),
        api.adminAuditLogs(100),
      ]);
      setStudents(stu);
      setOverview(ov);
      setAuditLogs(logs);
    } catch (err: any) {
      toast.push(err.message || "Could not update student account status.", "error");
    }
  };

  const loadApprovals = async (filterVal = approvalFilter) => {
    try {
      const data = await api.adminPendingPaperSubmissions(filterVal);
      setApprovalsData(data);
    } catch (err: any) {
      toast.push(err.message || "Could not load student contributions.", "error");
    }
  };

  useEffect(() => {
    loadApprovals(approvalFilter);
  }, [approvalFilter]);

  const handleInspectSubmission = async (id: number) => {
    try {
      const detail = await api.adminGetPaperSubmission(id);
      setInspectSub(detail);
      setRejectReason("");
    } catch (err: any) {
      toast.push(err.message || "Could not load submission details.", "error");
    }
  };

  const handlePreviewSubmissionPdf = async (apiPath: string) => {
    try {
      const url = await fetchAuthorizedBlobUrl(apiPath);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err: any) {
      toast.push(err.message || "Could not open PDF preview.", "error");
    }
  };

  const handleApproveSubmission = async (id: number) => {
    if (!window.confirm("Approve and publish this question paper to all students?")) return;
    try {
      const res = await api.adminApprovePaperSubmission(id);
      toast.push(`Approved & published to repository (Paper #${res.approved_paper_id}).`, "success");
      setInspectSub(null);
      await loadAll();
    } catch (err: any) {
      toast.push(err.message || "Approval failed.", "error");
    }
  };

  const handleRejectSubmission = async (id: number) => {
    const clean = rejectReason.trim();
    if (clean.length < 3) {
      toast.push("Please enter a clear rejection reason (at least 3 characters).", "error");
      return;
    }
    try {
      await api.adminRejectPaperSubmission(id, clean);
      toast.push("Submission rejected and student notified.", "success");
      setInspectSub(null);
      setRejectReason("");
      await loadAll();
    } catch (err: any) {
      toast.push(err.message || "Rejection failed.", "error");
    }
  };

  const tabTitles: Record<AdminTab, string> = {
    overview: "Admin Overview",
    students: "Student Management",
    activity: "Student Activity",
    performance: "Platform Academic Analytics",
    games: "Game Analytics",
    reviews: "Feedback Management",
    syllabus: "CBSE Syllabus Management",
    curriculum: "CBSE Chapter Management",
    lottie: "Lottie Buddy Assets & Versions",
    chatbot: "Chatbot Analytics",
    system: "System Monitoring & Versions",
    audit: "Audit Logs",
    pdf: "Test & Question Paper Management",
    approvals: "Student Contributions / Approvals",
    questions: "Question Bank Management",
    flagged: "Flagged Evaluations",
  };

  return (
    <AdminShell
      activeTab={tab}
      onSelectTab={(id) => setTab(id as AdminTab)}
      title={tabTitles[tab] || "Administrator Dashboard"}
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-400">
            Platform-wide real database metrics · Role-based administrator console · Zero student test-taking access.
          </p>
          <button
            type="button"
            onClick={loadAll}
            className="btn-secondary text-xs py-1.5 px-3.5 inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh Data
          </button>
        </div>

        {loadError && (
          <div className="rounded-xl bg-orange-500/15 border border-orange-400/35 px-4 py-3 text-sm text-orange-200">
            {loadError}
          </div>
        )}

        {loading && !overview && (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="glass-card h-24 animate-pulse" />
            ))}
          </div>
        )}

        {/* 1. OVERVIEW */}
        {tab === "overview" && overview && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Total Registered Students", val: overview.total_students },
                { label: "Active Students", val: overview.active_students ?? overview.total_students },
                { label: "Inactive Students", val: overview.inactive_students ?? 0 },
                { label: "Tests Evaluated", val: overview.total_tests_evaluated },
                { label: "Avg Platform Score", val: `${overview.average_platform_score}%` },
                { label: "Approved Questions", val: overview.approved_questions },
                { label: "Pending Review", val: overview.pending_review_questions },
                { label: "Pending Contributions", val: overview.pending_contributions ?? approvalsData.pending_count ?? 0 },
                { label: "Chat Messages", val: overview.total_chat_messages ?? 0 },
                { label: "Failed Chat Requests", val: overview.failed_chat_requests ?? 0 },
                { label: "Student Reviews", val: overview.total_reviews ?? 0 },
                { label: "Game Sessions (Subj / BB)", val: `${overview.total_game_sessions ?? 0} / ${overview.total_brain_break_sessions ?? 0}` },
                { label: "Flagged Evaluations", val: overview.flagged_evaluations },
              ].map((m) => (
                <div key={m.label} className="glass-card p-5">
                  <p className="text-xs text-slate-400">{m.label}</p>
                  <p className="font-display text-2xl font-bold text-white mt-1">{m.val}</p>
                </div>
              ))}
            </div>

            <div className="glass-card p-6">
              <h3 className="font-display font-semibold text-white mb-3">Recent Audit Activity</h3>
              {overview.recent_activity.length === 0 ? (
                <p className="text-xs text-slate-400">No audit logs recorded yet.</p>
              ) : (
                <div className="space-y-2 text-xs">
                  {overview.recent_activity.map((a: any) => (
                    <div
                      key={a.id}
                      className="flex justify-between items-center py-2 border-b border-white/5 text-slate-300"
                    >
                      <span>
                        <span className="font-mono text-electric-400">{a.action}</span> on{" "}
                        {a.entity_type} #{a.entity_id}
                      </span>
                      <span className="text-slate-500">
                        {a.created_at?.slice(0, 19).replace("T", " ")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 2. STUDENTS */}
        {tab === "students" && (() => {
          const filteredStudents = students.filter((s) => {
            const q = studentSearch.trim().toLowerCase();
            if (!q) return true;
            return (
              (s.full_name || "").toLowerCase().includes(q) ||
              (s.email || "").toLowerCase().includes(q)
            );
          });
          return (
          <div className="glass-card p-6 space-y-4 overflow-x-auto">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display font-semibold text-white flex items-center gap-2">
                <Users className="w-5 h-5 text-electric-400" /> Student Accounts ({filteredStudents.length})
              </h3>
              <div className="relative w-full sm:w-72">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={studentSearch}
                  onChange={(e) => setStudentSearch(e.target.value)}
                  placeholder="Search by name or email..."
                  className="input-futuristic pl-9 py-1.5 text-xs"
                />
              </div>
            </div>
            {filteredStudents.length === 0 ? (
              <p className="text-sm text-slate-400">No matching student accounts found.</p>
            ) : (
              <table className="w-full text-xs text-left">
                <thead className="text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 px-3">Email</th>
                    <th className="py-2 px-3">Registered</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3">Tests</th>
                    <th className="py-2 px-3">Avg Score</th>
                    <th className="py-2 pl-3 text-right">Manage</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {filteredStudents.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2.5 pr-3 font-medium text-white">{s.full_name}</td>
                      <td className="py-2.5 px-3 text-slate-400 font-mono">{s.email}</td>
                      <td className="py-2.5 px-3 text-slate-400">{s.created_at?.slice(0, 10) || "—"}</td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`px-2 py-0.5 rounded-full font-semibold ${
                            s.is_active
                              ? "bg-emerald-500/20 text-emerald-300"
                              : "bg-orange-500/20 text-orange-300"
                          }`}
                        >
                          {s.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-slate-200">{s.tests_attended}</td>
                      <td className="py-2.5 px-3 text-emerald-400 font-semibold">{s.average_score}%</td>
                      <td className="py-2.5 pl-3 text-right">
                        <button
                          type="button"
                          onClick={() => handleToggleStudentStatus(s.id, Boolean(s.is_active))}
                          className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition ${
                            s.is_active
                              ? "bg-orange-500/15 border-orange-400/35 text-orange-200 hover:bg-orange-500/25"
                              : "bg-emerald-500/15 border-emerald-400/35 text-emerald-200 hover:bg-emerald-500/25"
                          }`}
                        >
                          {s.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          );
        })()}

        {/* 3. STUDENT ACTIVITY */}
        {tab === "activity" && activity && (
          <div className="space-y-6">
            <div className="glass-card p-6 overflow-x-auto">
              <h3 className="font-display font-semibold text-white mb-4 flex items-center gap-2">
                <Activity className="w-5 h-5 text-cyan-400" /> Student Engagement &amp; Active Days
              </h3>
              <table className="w-full text-xs text-left">
                <thead className="text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-3">Student</th>
                    <th className="py-2 px-3">Logins</th>
                    <th className="py-2 px-3">Distinct Active Days</th>
                    <th className="py-2 px-3">Last Login</th>
                    <th className="py-2 px-3">Last Active</th>
                    <th className="py-2 px-3">Tests</th>
                    <th className="py-2 px-3">Chats</th>
                    <th className="py-2 pl-3">Games / BB</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {activity.students.map((s: any) => (
                    <tr key={s.student_id}>
                      <td className="py-2.5 pr-3 font-medium text-white">{s.full_name}</td>
                      <td className="py-2.5 px-3 text-slate-200">{s.login_count}</td>
                      <td className="py-2.5 px-3 text-cyan-300 font-semibold">{s.distinct_active_days}</td>
                      <td className="py-2.5 px-3 text-slate-400">
                        {s.last_login_at ? s.last_login_at.slice(0, 16).replace("T", " ") : "Never"}
                      </td>
                      <td className="py-2.5 px-3 text-slate-400">
                        {s.last_active_at ? s.last_active_at.slice(0, 16).replace("T", " ") : "—"}
                      </td>
                      <td className="py-2.5 px-3 text-emerald-300">{s.tests_completed}</td>
                      <td className="py-2.5 px-3 text-purple-300">{s.chat_messages_sent}</td>
                      <td className="py-2.5 pl-3 text-slate-300">
                        {s.game_sessions} / {s.brain_break_sessions}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="glass-card p-6">
              <h3 className="font-display font-semibold text-white mb-3 text-sm">
                Recent Login Sessions
              </h3>
              {activity.recent_sessions.length === 0 ? (
                <p className="text-xs text-slate-400">
                  No login sessions recorded yet (new logins after this update will appear here).
                </p>
              ) : (
                <div className="space-y-2 text-xs">
                  {activity.recent_sessions.map((l: any) => (
                    <div key={l.id} className="flex flex-wrap justify-between gap-2 py-2 border-b border-white/5 text-slate-300">
                      <span className="font-medium text-white">{l.user_name}</span>
                      <span className="text-slate-400">
                        Login: {l.login_at?.slice(0, 19).replace("T", " ")} · Last Active:{" "}
                        {l.last_active_at?.slice(0, 19).replace("T", " ")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 4. PERFORMANCE ANALYTICS */}
        {tab === "performance" && perf && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="glass-card p-6">
              <h3 className="font-display font-semibold text-white mb-4">
                Subject-wise Average Score (%)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={perf.subject_performance}>
                    <XAxis dataKey="subject_name" stroke="#94a3b8" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0d1230",
                        border: "1px solid rgba(255,255,255,0.12)",
                        borderRadius: "12px",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="average_score" radius={[8, 8, 0, 0]} name="Avg %">
                      {perf.subject_performance.map((entry: any) => (
                        <Cell key={entry.subject_id} fill={entry.accent_color || "#3b82f6"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-card p-6">
              <h3 className="font-display font-semibold text-white mb-4">
                Score Distribution ({perf.total_evaluated_tests} Tests)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={perf.score_distribution}>
                    <XAxis dataKey="range" stroke="#94a3b8" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#64748b" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0d1230",
                        border: "1px solid rgba(255,255,255,0.12)",
                        borderRadius: "12px",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="count" fill="#a855f7" radius={[8, 8, 0, 0]} name="Tests" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* GAME ANALYTICS */}
        {tab === "games" && gameStats && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="glass-card p-5">
                <p className="text-xs text-slate-400">Brain Break Pool</p>
                <p className="font-display text-2xl font-bold text-fuchsia-300">{gameStats.brain_break.pool_size} puzzles</p>
              </div>
              <div className="glass-card p-5">
                <p className="text-xs text-slate-400">Brain Break Sessions</p>
                <p className="font-display text-2xl font-bold text-white">{gameStats.brain_break.total_sessions}</p>
              </div>
              <div className="glass-card p-5">
                <p className="text-xs text-slate-400">Brain Break Completion</p>
                <p className="font-display text-2xl font-bold text-emerald-400">{gameStats.brain_break.completion_rate_pct}%</p>
              </div>
              <div className="glass-card p-5">
                <p className="text-xs text-slate-400">Brain Break Avg Score</p>
                <p className="font-display text-2xl font-bold text-cyan-300">{gameStats.brain_break.average_score}</p>
              </div>
            </div>

            <div className="glass-card p-6 overflow-x-auto">
              <h3 className="font-display font-semibold text-white mb-4">Subject Game Analytics &amp; Pool Coverage</h3>
              <table className="w-full text-xs text-left">
                <thead className="text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-3">Subject</th>
                    <th className="py-2 px-3">Game</th>
                    <th className="py-2 px-3">Unique Pool</th>
                    <th className="py-2 px-3">Sessions</th>
                    <th className="py-2 px-3">Completion</th>
                    <th className="py-2 px-3">Avg Score</th>
                    <th className="py-2 pl-3">Seen Tracking Rows</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {gameStats.subjects.map((g: any) => (
                    <tr key={g.subject_id}>
                      <td className="py-2.5 pr-3 font-medium text-white">{g.subject_name}</td>
                      <td className="py-2.5 px-3 text-slate-300">{g.game_name}</td>
                      <td className="py-2.5 px-3 font-mono text-cyan-300">{g.pool_size}</td>
                      <td className="py-2.5 px-3 text-slate-200">{g.total_sessions}</td>
                      <td className="py-2.5 px-3 text-emerald-400">{g.completion_rate_pct}%</td>
                      <td className="py-2.5 px-3 font-mono text-amber-300">{g.average_score}</td>
                      <td className="py-2.5 pl-3 text-slate-400">{g.unique_seen_records}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 5. REVIEWS */}
        {tab === "reviews" && reviewsData && (() => {
          const allReviews: any[] = reviewsData.reviews || [];
          const filteredReviews = allReviews.filter((r) => {
            if (reviewCatFilter !== "all" && r.category !== reviewCatFilter) return false;
            if (reviewRatingFilter !== "all" && String(r.rating) !== reviewRatingFilter) return false;
            return true;
          });
          const ratingTrend = [1, 2, 3, 4, 5].map((star) => ({
            stars: `${star}★`,
            count: allReviews.filter((r) => r.rating === star).length,
          }));
          return (
          <div className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-5 grid grid-cols-2 gap-4">
                <div className="glass-card p-5">
                  <p className="text-xs text-slate-400">Total Reviews</p>
                  <p className="font-display text-2xl font-bold text-white">{reviewsData.total_reviews}</p>
                </div>
                <div className="glass-card p-5">
                  <p className="text-xs text-slate-400">Average Rating</p>
                  <p className="font-display text-2xl font-bold text-amber-300 flex items-center gap-1.5">
                    <Star className="w-5 h-5 fill-amber-400 text-amber-400" />
                    {reviewsData.average_rating || "—"}
                  </p>
                </div>
                <div className="col-span-2 glass-card p-4 flex flex-wrap gap-2 items-center">
                  <select
                    value={reviewCatFilter}
                    onChange={(e) => setReviewCatFilter(e.target.value)}
                    className="input-futuristic w-auto text-xs py-1.5"
                  >
                    <option value="all" className="bg-navy-950">All Categories</option>
                    <option value="animations_design" className="bg-navy-950">Animations &amp; Design</option>
                    <option value="ui" className="bg-navy-950">User Interface</option>
                    <option value="chatbot" className="bg-navy-950">Chatbot</option>
                    <option value="test_generation" className="bg-navy-950">Test Generation</option>
                    <option value="games" className="bg-navy-950">Games</option>
                    <option value="syllabus_content" className="bg-navy-950">Syllabus &amp; Content</option>
                    <option value="performance" className="bg-navy-950">Performance</option>
                    <option value="other" className="bg-navy-950">Other</option>
                  </select>
                  <select
                    value={reviewRatingFilter}
                    onChange={(e) => setReviewRatingFilter(e.target.value)}
                    className="input-futuristic w-auto text-xs py-1.5"
                  >
                    <option value="all" className="bg-navy-950">All Ratings</option>
                    {[5, 4, 3, 2, 1].map((n) => (
                      <option key={n} value={String(n)} className="bg-navy-950">{n} Stars</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="lg:col-span-7 glass-card p-4 h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={ratingTrend}>
                    <XAxis dataKey="stars" stroke="#94a3b8" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#64748b" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0d1230",
                        border: "1px solid rgba(255,255,255,0.12)",
                        borderRadius: "12px",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="count" fill="#fbbf24" radius={[6, 6, 0, 0]} name="Reviews" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {filteredReviews.length === 0 ? (
              <div className="glass-card p-8 text-center text-sm text-slate-400">
                No matching student reviews found.
              </div>
            ) : (
              filteredReviews.map((r: any) => (
                <div key={r.id} className={`glass-card p-5 space-y-2 ${r.is_flagged ? "border-orange-400/45" : ""}`}>
                  <div className="flex flex-wrap justify-between gap-2 text-xs">
                    <span className="font-semibold text-white">
                      {r.student_name}{" "}
                      <span className="text-amber-300 ml-2">{"★".repeat(r.rating)}</span>
                      <span className="text-slate-400 ml-2 capitalize">· {r.category.replace(/_/g, " ")}</span>
                      {r.is_flagged && <span className="ml-2 px-1.5 py-0.5 rounded bg-orange-500/20 text-orange-300">Flagged</span>}
                    </span>
                    <span className="text-slate-500">{r.created_at?.slice(0, 16).replace("T", " ")}</span>
                  </div>
                  <p className="text-sm text-slate-200">{r.comment}</p>
                  {r.admin_reply && (
                    <p className="text-xs text-cyan-300 bg-cyan-500/10 border border-cyan-400/25 rounded-lg px-3 py-2">
                      <strong>Admin Reply:</strong> {r.admin_reply}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => handleReplyReview(r.id)}
                      className="btn-secondary text-xs py-1 px-3 inline-flex items-center gap-1"
                    >
                      <MessageSquare className="w-3.5 h-3.5" /> {r.admin_reply ? "Edit Reply" : "Reply"}
                    </button>
                    <button
                      onClick={() => handleToggleFlagReview(r.id, Boolean(r.is_flagged))}
                      className="px-3 py-1 rounded-lg bg-amber-500/15 border border-amber-400/30 text-amber-200 text-xs"
                    >
                      {r.is_flagged ? "Unflag" : "Flag"}
                    </button>
                    <button
                      onClick={() => handleDeleteReview(r.id)}
                      className="px-3 py-1 rounded-lg bg-orange-500/15 border border-orange-400/30 text-orange-200 text-xs"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
          );
        })()}

        {/* 6. SYLLABUS UPDATES */}
        {tab === "syllabus" && syllabusData && (
          <div className="space-y-5">
            <div className="glass-card p-6 flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1 text-xs">
                <h3 className="font-display text-lg font-bold text-white">Official CBSE Syllabus Monitoring</h3>
                <p className="text-slate-400">
                  Source:{" "}
                  <a
                    href={syllabusData.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-electric-400 hover:underline"
                  >
                    {syllabusData.source_url}
                  </a>
                </p>
                <p className="text-slate-300">
                  Current Version: <strong>{syllabusData.current_version || "Not checked yet"}</strong> ·
                  Previous: <strong>{syllabusData.previous_version || "—"}</strong> ·
                  Status: <span className="capitalize text-amber-300">{syllabusData.update_status}</span>
                </p>
                <p className="text-slate-400">
                  Last Checked: {syllabusData.last_checked_at?.slice(0, 19).replace("T", " ") || "Never"} ·
                  Last Successful Update:{" "}
                  {syllabusData.last_successful_update_at?.slice(0, 19).replace("T", " ") || "None"}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => handleCheckSyllabus("2025-26")}
                  disabled={checkingSyllabus}
                  className="btn-secondary text-xs py-2 px-3.5"
                >
                  Check 2025–26
                </button>
                <button
                  onClick={() => handleCheckSyllabus("2026-27")}
                  disabled={checkingSyllabus}
                  className="btn-secondary text-xs py-2 px-3.5"
                >
                  Check 2026–27
                </button>
                <button
                  onClick={() => handleCheckSyllabus("all")}
                  disabled={checkingSyllabus}
                  className="btn-primary text-xs py-2 px-4"
                >
                  <RefreshCw className={`w-4 h-4 ${checkingSyllabus ? "animate-spin" : ""}`} />
                  {checkingSyllabus ? "Checking..." : "Check Both"}
                </button>
              </div>
            </div>

            {syllabusData.extraction_errors && (
              <div className="rounded-xl bg-orange-500/15 border border-orange-400/35 p-4 text-xs text-orange-200">
                <strong>Latest Extraction Error:</strong> {syllabusData.extraction_errors}
              </div>
            )}

            <div className="glass-card p-6 space-y-3">
              <h4 className="font-semibold text-white text-sm">Syllabus Version History</h4>
              {syllabusData.history.length === 0 ? (
                <p className="text-xs text-slate-400">
                  No syllabus checks recorded yet. Click &quot;Check Official CBSE Source&quot; to record a genuine check.
                </p>
              ) : (
                syllabusData.history.map((h: any) => (
                  <div key={h.id} className="rounded-xl bg-white/5 border border-white/10 p-4 text-xs space-y-1">
                    <div className="flex flex-wrap justify-between gap-2">
                      <span className="font-semibold text-white">
                        v{h.version_number} {h.previous_version ? `(prev: v${h.previous_version})` : ""}
                      </span>
                      <span className="capitalize px-2 py-0.5 rounded bg-white/10 text-slate-200">
                        {h.update_status}
                      </span>
                    </div>
                    <p className="text-slate-300">{h.summary}</p>
                    {h.extraction_errors && <p className="text-orange-300">{h.extraction_errors}</p>}
                    <p className="text-slate-500">
                      Checked: {h.last_checked_at?.slice(0, 19).replace("T", " ")}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {/* 7. LOTTIE BUDDY1 UPDATES */}
        {tab === "lottie" && lottieData && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <form onSubmit={handleUploadLottie} className="lg:col-span-5 glass-card p-6 space-y-4">
              <h3 className="font-display font-semibold text-white text-lg flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-cyan-400" /> Upload Lottie Buddy1 Asset
              </h3>
              <p className="text-xs text-slate-400">
                Upload your original Lottie robot <code className="text-cyan-300">.json</code> file to replace the bundled asset. A genuine new version record is created automatically.
              </p>
              <input
                type="file"
                required
                accept=".json"
                onChange={(e) => setLottieFile(e.target.files?.[0] || null)}
                className="input-futuristic text-xs"
              />
              <input
                value={lottieVersion}
                onChange={(e) => setLottieVersion(e.target.value)}
                placeholder="Version number (optional, auto-bumps patch)"
                className="input-futuristic text-xs"
              />
              <textarea
                rows={2}
                value={lottieDesc}
                onChange={(e) => setLottieDesc(e.target.value)}
                placeholder="Update description (e.g. Restored original Lottie Buddy1 robot JSON)"
                className="input-futuristic text-xs"
              />
              <button type="submit" disabled={uploadingLottie || !lottieFile} className="btn-primary w-full py-2.5 text-xs">
                {uploadingLottie ? "Uploading & Recording Version..." : "Upload & Activate Asset"}
              </button>
            </form>

            <div className="lg:col-span-7 glass-card p-6 space-y-4">
              <div className="flex flex-wrap justify-between gap-2 text-xs">
                <div>
                  <h3 className="font-display font-semibold text-white text-lg">
                    {lottieData.chatbot_name} Version History
                  </h3>
                  <p className="text-slate-400">
                    Current: <strong className="text-emerald-400">v{lottieData.current_version || "—"}</strong> ·
                    Previous: <strong>{lottieData.previous_version ? `v${lottieData.previous_version}` : "None"}</strong> ·
                    Active Asset: <code className="text-cyan-300">{lottieData.active_asset || "None"}</code>
                  </p>
                </div>
              </div>
              {lottieData.history.length === 0 ? (
                <p className="text-xs text-slate-400">No Lottie Buddy1 version records found.</p>
              ) : (
                <div className="space-y-3">
                  {lottieData.history.map((v: any) => (
                    <div key={v.id} className="rounded-xl bg-white/5 border border-white/10 p-4 text-xs space-y-1">
                      <div className="flex flex-wrap justify-between gap-2">
                        <span className="font-semibold text-white">
                          v{v.version_number} · {v.asset_name} ({v.component_name})
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded font-semibold ${
                            v.is_active ? "bg-emerald-500/20 text-emerald-300" : "bg-slate-700 text-slate-300"
                          }`}
                        >
                          {v.is_active ? "Active" : "Inactive"}
                        </span>
                      </div>
                      <p className="text-slate-300">{v.update_description}</p>
                      <p className="text-slate-500">
                        SHA-256: <code>{v.asset_hash}</code> · By: {v.updated_by_name} ·{" "}
                        {v.created_at?.slice(0, 19).replace("T", " ")}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 8. CHATBOT ANALYTICS */}
        {tab === "chatbot" && chatbotStats && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
              {[
                { label: "Conversations", val: chatbotStats.total_conversations },
                { label: "User Messages", val: chatbotStats.total_user_messages },
                { label: "Successful Replies", val: chatbotStats.successful_responses },
                { label: "Failed Requests", val: chatbotStats.failed_requests },
                { label: "Avg Latency", val: `${chatbotStats.avg_response_time_ms} ms` },
              ].map((s) => (
                <div key={s.label} className="glass-card p-5">
                  <p className="text-xs text-slate-400">{s.label}</p>
                  <p className="font-display text-2xl font-bold text-white mt-1">{s.val}</p>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="glass-card p-6">
                <h3 className="font-display font-semibold text-white mb-3 flex items-center gap-2">
                  <Bot className="w-5 h-5 text-electric-400" /> Questions by Subject
                </h3>
                {chatbotStats.subject_breakdown.length === 0 ? (
                  <p className="text-xs text-slate-400">No chatbot messages recorded yet.</p>
                ) : (
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chatbotStats.subject_breakdown}>
                        <XAxis dataKey="subject" stroke="#94a3b8" fontSize={11} />
                        <YAxis allowDecimals={false} stroke="#64748b" fontSize={11} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0d1230",
                            border: "1px solid rgba(255,255,255,0.12)",
                            borderRadius: "12px",
                            color: "#fff",
                          }}
                        />
                        <Bar dataKey="count" fill="#38bdf8" radius={[8, 8, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              <div className="glass-card p-6 space-y-3">
                <h3 className="font-display font-semibold text-white">Recent Failed Chatbot Requests</h3>
                {chatbotStats.recent_errors.length === 0 ? (
                  <p className="text-xs text-emerald-300">Zero failed requests recorded.</p>
                ) : (
                  chatbotStats.recent_errors.map((err: any) => (
                    <div key={err.id} className="rounded-xl bg-orange-500/10 border border-orange-400/25 p-3 text-xs">
                      <div className="flex justify-between gap-2 text-orange-300 font-semibold">
                        <span>{err.error_code || "error"}</span>
                        <span>{err.created_at?.slice(0, 16).replace("T", " ")}</span>
                      </div>
                      <p className="text-slate-200 mt-1">{err.message}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* 9. SYSTEM MONITORING + APP VERSION HISTORY */}
        {tab === "system" && sysMon && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="glass-card p-5 space-y-1">
                <p className="text-xs text-slate-400 flex items-center gap-1.5">
                  <Server className="w-4 h-4 text-emerald-400" /> Backend Status
                </p>
                <p className="font-display text-xl font-bold text-emerald-400 capitalize">{sysMon.backend_status}</p>
                <p className="text-[11px] text-slate-500">Env: {sysMon.environment}</p>
              </div>
              <div className="glass-card p-5 space-y-1">
                <p className="text-xs text-slate-400 flex items-center gap-1.5">
                  <Database className="w-4 h-4 text-cyan-400" /> Database
                </p>
                <p className="font-display text-xl font-bold text-white capitalize">
                  {sysMon.database.status} ({sysMon.database.dialect})
                </p>
                <p className="text-[11px] text-slate-500">
                  {sysMon.database.size_kb ? `${sysMon.database.size_kb} KB` : "External DB"}
                </p>
              </div>
              <div className="glass-card p-5 space-y-1">
                <p className="text-xs text-slate-400">Gemini API</p>
                <p className={`font-display text-xl font-bold ${sysMon.gemini_api.key_configured ? "text-emerald-400" : "text-orange-400"}`}>
                  {sysMon.gemini_api.key_configured ? "Key Configured" : "Missing Key"}
                </p>
                <p className="text-[11px] text-slate-500">Model: {sysMon.gemini_api.model}</p>
              </div>
              <div className="glass-card p-5 space-y-1">
                <p className="text-xs text-slate-400">OCR Pipeline</p>
                <p className="font-display text-xl font-bold text-white capitalize">
                  {sysMon.ocr.configured_engine}
                </p>
                <p className="text-[11px] text-slate-500">
                  Tesseract: {sysMon.ocr.tesseract_detected ? "Detected" : "Not found"} · Gemini Vision:{" "}
                  {sysMon.ocr.gemini_vision_key_present ? "Ready" : "Off"}
                </p>
              </div>
            </div>

            {sysMon.component_versions && (
              <div className="glass-card p-6 space-y-3 overflow-x-auto">
                <h3 className="font-display font-semibold text-white">Component &amp; Asset Version Registry</h3>
                <table className="w-full text-xs text-left">
                  <thead className="text-slate-400 border-b border-white/10">
                    <tr>
                      <th className="py-2 pr-3">Component</th>
                      <th className="py-2 px-3">Version</th>
                      <th className="py-2 pl-3">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {sysMon.component_versions.map((cv: any) => (
                      <tr key={cv.name}>
                        <td className="py-2 pr-3 font-medium text-white">{cv.name}</td>
                        <td className="py-2 px-3 font-mono text-emerald-400">{cv.version}</td>
                        <td className="py-2 pl-3 text-slate-400 font-mono">{cv.source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {sysMon.syllabus_scheduler && (
              <div className="glass-card p-5 text-xs space-y-1">
                <h3 className="font-display font-semibold text-white text-sm">Persistent Syllabus Scheduler</h3>
                <p className="text-slate-300">
                  Sessions Monitored: <strong>{(sysMon.syllabus_scheduler.sessions_monitored || []).join(", ")}</strong> ·
                  Last Run: <strong>{sysMon.syllabus_scheduler.last_run_at?.slice(0, 19).replace("T", " ") || "Never run yet"}</strong>
                </p>
                <p className="text-slate-400">
                  Worker Command: <code className="text-cyan-300">{sysMon.syllabus_scheduler.command}</code>
                </p>
              </div>
            )}

            {appVerData && (
              <div className="glass-card p-6 space-y-3">
                <h3 className="font-display font-semibold text-white">
                  Application Version History (Current: v{appVerData.current_version})
                </h3>
                <p className="text-xs text-slate-400">
                  Source of truth: <code>{appVerData.source}</code>
                </p>
                {appVerData.history.length === 0 ? (
                  <p className="text-xs text-slate-400">No app version history records yet.</p>
                ) : (
                  <div className="space-y-2 text-xs">
                    {appVerData.history.map((v: any) => (
                      <div key={v.id} className="rounded-xl bg-white/5 border border-white/10 p-3 flex flex-wrap justify-between gap-2">
                        <div>
                          <span className="font-semibold text-white">v{v.version_number}</span>
                          {v.previous_version && <span className="text-slate-400 ml-2">(prev: v{v.previous_version})</span>}
                          <p className="text-slate-300 mt-0.5">{v.description}</p>
                        </div>
                        <span className="text-slate-500">{v.created_at?.slice(0, 19).replace("T", " ")}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* PDF INGESTION */}
        {tab === "pdf" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <form onSubmit={handleUploadPdf} className="lg:col-span-6 glass-card p-6 space-y-4">
              <h3 className="font-display font-semibold text-white text-lg flex items-center gap-2">
                <FileUp className="w-5 h-5 text-electric-400" /> Upload Question Paper PDF
              </h3>
              <p className="text-xs text-slate-400">
                PyMuPDF extracts text, detects question numbers, marks, and MCQ options, and flags duplicates automatically. Every extracted question enters <span className="text-amber-300">pending_review</span> until you approve it.
              </p>
              <input
                required
                value={pdfTitle}
                onChange={(e) => setPdfTitle(e.target.value)}
                placeholder="Paper Title (e.g. CBSE Chemistry 2024 Set 1)"
                className="input-futuristic"
              />
              <div className="grid grid-cols-2 gap-3">
                <select value={pdfSubjectId} onChange={(e) => setPdfSubjectId(Number(e.target.value))} className="input-futuristic">
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id} className="bg-navy-950">{s.name}</option>
                  ))}
                </select>
                <select value={pdfChapterId} onChange={(e) => setPdfChapterId(Number(e.target.value))} className="input-futuristic">
                  {chapters.map((c) => (
                    <option key={c.id} value={c.id} className="bg-navy-950">{c.name}</option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input type="number" value={pdfYear} onChange={(e) => setPdfYear(Number(e.target.value))} className="input-futuristic" placeholder="Year" />
                <input value={pdfRef} onChange={(e) => setPdfRef(e.target.value)} className="input-futuristic" placeholder="Source Reference" />
              </div>
              <input type="file" required accept=".pdf" onChange={(e) => setPdfFile(e.target.files?.[0] || null)} className="input-futuristic text-xs" />
              <button type="submit" disabled={uploading} className="btn-primary w-full py-2.5">
                {uploading ? "Extracting & Checking Duplicates..." : "Upload & Process PDF"}
              </button>
            </form>

            <div className="lg:col-span-6 glass-card p-6 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-display font-semibold text-white text-lg">Uploaded Paper Registry</h3>
                <button type="button" disabled={importingDir} onClick={handleImportDataDir} className="btn-secondary text-xs py-1.5 px-3">
                  {importingDir ? "Importing PDFs..." : "Import backend/data PDFs"}
                </button>
              </div>
              <div className="space-y-2.5 max-h-96 overflow-y-auto">
                {papers.map((p) => (
                  <div key={p.id} className="rounded-xl bg-white/5 border border-white/10 p-3.5 text-xs space-y-1">
                    <div className="flex justify-between gap-2">
                      <span className="font-semibold text-white">{p.title}</span>
                      <span className="text-electric-400 font-mono">{p.academic_year}</span>
                    </div>
                    <p className="text-slate-400">
                      {p.subject_name} · {p.questions_count} questions · Status:{" "}
                      <span className="capitalize text-emerald-300">{p.extraction_status}</span>
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* STUDENT CONTRIBUTIONS / QUESTION PAPER APPROVALS */}
        {tab === "approvals" && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-display font-bold text-white text-lg flex items-center gap-2">
                  <FileCheck2 className="w-5 h-5 text-electric-400" />
                  Student Question Paper Approvals ({approvalsData.pending_count} pending)
                </h3>
                <p className="text-xs text-slate-400">
                  Review extracted text, subject validation confidence, and PDF preview before publishing to the central repository.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {["pending_review", "approved", "rejected", "all"].map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setApprovalFilter(f)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                      approvalFilter === f
                        ? "bg-amber-500/25 border-amber-400 text-amber-100"
                        : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                    }`}
                  >
                    {f === "pending_review" ? "Pending" : f.charAt(0).toUpperCase() + f.slice(1)}
                  </button>
                ))}
              </div>
            </div>

            {approvalsData.submissions.length === 0 ? (
              <div className="glass-card p-8 text-center text-sm text-slate-400">
                No student question paper submissions match this filter.
              </div>
            ) : (
              <div className="space-y-3">
                {approvalsData.submissions.map((s: any) => (
                  <div key={s.id} className="glass-card p-5 space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                          <span className="font-mono text-electric-400 font-semibold">#{s.id}</span>
                          <span className="font-semibold text-white">{s.subject_name}</span>
                          <span className="text-slate-400">· {s.academic_year}</span>
                          <span className="text-slate-400">· {s.exam_type}</span>
                          <span
                            className={`px-2 py-0.5 rounded-full font-semibold ${
                              s.submission_status === "approved"
                                ? "bg-emerald-500/20 text-emerald-300"
                                : s.submission_status === "rejected"
                                ? "bg-orange-500/20 text-orange-300"
                                : "bg-amber-500/20 text-amber-300"
                            }`}
                          >
                            {s.submission_status.replace(/_/g, " ")}
                          </span>
                        </div>
                        <p className="text-sm font-semibold text-white">{s.title}</p>
                        <p className="text-xs text-slate-400">
                          Student: <strong className="text-slate-200">{s.student_name}</strong> ({s.student_email}) · Uploaded:{" "}
                          {s.created_at?.slice(0, 16).replace("T", " ")}
                        </p>
                        <p className="text-[11px] text-cyan-300">
                          Validation: {s.validation_status.replace(/_/g, " ")} · Detected:{" "}
                          {s.detected_subject || "Unclear"} ({Math.round((s.validation_confidence || 0) * 100)}%)
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => handlePreviewSubmissionPdf(s.preview_url)}
                          className="btn-secondary text-xs py-1.5 px-3 inline-flex items-center gap-1"
                        >
                          <ExternalLink className="w-3.5 h-3.5" /> PDF
                        </button>
                        <button
                          type="button"
                          onClick={() => handleInspectSubmission(s.id)}
                          className="btn-primary text-xs py-1.5 px-3"
                        >
                          Inspect &amp; Review
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {inspectSub && (
              <div
                role="dialog"
                aria-modal="true"
                className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm"
              >
                <div className="w-full max-w-2xl max-h-[88vh] flex flex-col rounded-3xl bg-navy-950 border border-amber-400/35 p-6 space-y-4 overflow-y-auto">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h4 className="font-display text-xl font-bold text-white">{inspectSub.title}</h4>
                      <p className="text-xs text-slate-400">
                        #{inspectSub.id} · {inspectSub.student_name} ({inspectSub.student_email}) ·{" "}
                        {inspectSub.subject_name} · {inspectSub.academic_year}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setInspectSub(null)}
                      className="text-xs text-slate-400 hover:text-white px-2 py-1"
                    >
                      Close
                    </button>
                  </div>

                  <div className="rounded-xl bg-white/5 border border-white/10 p-3.5 text-xs space-y-1">
                    <p className="text-cyan-300 font-semibold">
                      Validation Result: {inspectSub.validation_status.replace(/_/g, " ")} (
                      {Math.round((inspectSub.validation_confidence || 0) * 100)}%)
                    </p>
                    <p className="text-slate-300">{inspectSub.validation_message}</p>
                  </div>

                  <div>
                    <p className="text-xs font-semibold text-slate-300 mb-1.5">Extracted Text Preview</p>
                    <pre className="max-h-52 overflow-y-auto rounded-xl bg-black/45 border border-white/10 p-3 text-[11px] font-mono text-slate-200 whitespace-pre-wrap">
                      {inspectSub.extracted_text || "(No embedded text extracted — inspect PDF directly.)"}
                    </pre>
                  </div>

                  <button
                    type="button"
                    onClick={() => handlePreviewSubmissionPdf(inspectSub.preview_url)}
                    className="btn-secondary text-xs py-2 px-4 self-start inline-flex items-center gap-1.5"
                  >
                    <ExternalLink className="w-4 h-4" /> Open Full PDF Preview
                  </button>

                  {inspectSub.submission_status === "pending_review" ||
                  inspectSub.submission_status === "under_review" ? (
                    <div className="space-y-3 pt-3 border-t border-white/10">
                      <textarea
                        rows={2}
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                        placeholder="Rejection reason (required if rejecting)..."
                        className="input-futuristic text-xs"
                      />
                      <div className="flex flex-wrap justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => handleRejectSubmission(inspectSub.id)}
                          className="px-4 py-2 rounded-xl bg-orange-500/20 border border-orange-400/40 text-orange-200 text-xs font-semibold inline-flex items-center gap-1.5"
                        >
                          <XCircle className="w-4 h-4" /> Reject
                        </button>
                        <button
                          type="button"
                          onClick={() => handleApproveSubmission(inspectSub.id)}
                          className="px-4 py-2 rounded-xl bg-emerald-500/25 border border-emerald-400/45 text-emerald-100 text-xs font-semibold inline-flex items-center gap-1.5"
                        >
                          <CheckCircle2 className="w-4 h-4" /> Approve &amp; Publish
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400">
                      Status: <strong className="capitalize text-white">{inspectSub.submission_status}</strong>
                      {inspectSub.rejection_reason ? ` · Reason: ${inspectSub.rejection_reason}` : ""}
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* QUESTION BANK REVIEW */}
        {tab === "questions" && (
          <div className="space-y-3">
            {questions.map((q) => (
              <div key={q.id} className="glass-card p-5 space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex-1 min-w-[220px]">
                    <div className="flex flex-wrap items-center gap-2 text-[11px] mb-1">
                      <span className="font-semibold text-electric-400">#{q.id}</span>
                      <span className="text-slate-300">{q.subject_name} · {q.chapter_name}</span>
                      <span className="px-2 py-0.5 rounded bg-white/5 text-slate-300">{q.marks}M · {q.question_type}</span>
                      {q.is_demo && <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 font-mono">[DEMO]</span>}
                      {q.is_duplicate_of_id && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-orange-500/20 text-orange-300">
                          <AlertTriangle className="w-3 h-3" /> Duplicate of #{q.is_duplicate_of_id} ({Math.round((q.similarity_score || 0) * 100)}%)
                        </span>
                      )}
                      <span
                        className={`px-2 py-0.5 rounded capitalize font-semibold ${
                          q.status === "approved"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : q.status === "pending_review"
                            ? "bg-amber-500/20 text-amber-300"
                            : "bg-slate-700 text-slate-300"
                        }`}
                      >
                        {q.status.replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-sm text-white">{q.question_text}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {q.status !== "approved" && (
                      <button onClick={() => handleModerateQuestion(q.id, "approved")} className="px-3 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-xs font-semibold inline-flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                      </button>
                    )}
                    {q.status !== "rejected" && (
                      <button onClick={() => handleModerateQuestion(q.id, "rejected")} className="px-3 py-1.5 rounded-lg bg-orange-500/15 text-orange-300 border border-orange-400/30 text-xs font-semibold inline-flex items-center gap-1">
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* FLAGGED AI EVALUATIONS */}
        {tab === "flagged" && (
          <div className="space-y-4">
            {flagged.length === 0 ? (
              <div className="glass-card p-8 text-center text-sm text-slate-400">
                No low-confidence AI evaluations currently require manual review.
              </div>
            ) : (
              flagged.map((ev) => (
                <div key={ev.evaluation_id} className="glass-card p-5 space-y-3">
                  <div className="flex justify-between gap-3">
                    <div>
                      <p className="text-xs text-amber-300 font-semibold">{ev.review_reason}</p>
                      <p className="text-sm font-semibold text-white mt-1">{ev.question_text}</p>
                    </div>
                    <button onClick={() => handleResolveFlagged(ev.evaluation_id, ev.max_marks)} className="btn-primary text-xs py-2 px-4 shrink-0 self-start">
                      Assign Marks
                    </button>
                  </div>
                  <div className="text-xs text-slate-300 bg-white/5 rounded-xl p-3">
                    <span className="font-semibold text-slate-200">{ev.student_name}&apos;s answer: </span>
                    {ev.student_answer || "Empty"}
                  </div>
                  <p className="text-xs text-slate-400">
                    Current AI Score: {ev.awarded_marks}/{ev.max_marks} · Confidence: {Math.round(ev.confidence * 100)}%
                  </p>
                </div>
              ))
            )}
          </div>
        )}

        {/* AUDIT LOGS */}
        {tab === "audit" && (
          <div className="glass-card p-6 space-y-4 overflow-x-auto">
            <h3 className="font-display font-semibold text-white flex items-center gap-2">
              <ScrollText className="w-5 h-5 text-amber-300" /> Administrator &amp; Security Audit Logs
            </h3>
            {auditLogs.length === 0 ? (
              <p className="text-xs text-slate-400">No audit events recorded yet.</p>
            ) : (
              <table className="w-full text-xs text-left">
                <thead className="text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-3">Timestamp</th>
                    <th className="py-2 px-3">Actor</th>
                    <th className="py-2 px-3">Action</th>
                    <th className="py-2 px-3">Entity</th>
                    <th className="py-2 pl-3">IP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {auditLogs.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2 pr-3 text-slate-400 whitespace-nowrap">
                        {a.created_at?.slice(0, 19).replace("T", " ")}
                      </td>
                      <td className="py-2 px-3 text-white font-medium">{a.actor_name}</td>
                      <td className="py-2 px-3 font-mono text-electric-400">{a.action}</td>
                      <td className="py-2 px-3 text-slate-300">
                        {a.entity_type} {a.entity_id ? `#${a.entity_id}` : ""}
                      </td>
                      <td className="py-2 pl-3 font-mono text-slate-500">{a.ip_address || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}

        {/* CURRICULUM */}
        {tab === "curriculum" && (
          <form onSubmit={handleAddChapter} className="max-w-lg glass-card p-6 space-y-4">
            <h3 className="font-display font-semibold text-white text-lg flex items-center gap-2">
              <Plus className="w-5 h-5 text-electric-400" /> Add Chapter (CBSE Class 12)
            </h3>
            <select value={chapSubjId} onChange={(e) => setChapSubjId(Number(e.target.value))} className="input-futuristic">
              {subjects.map((s) => (
                <option key={s.id} value={s.id} className="bg-navy-950">{s.name}</option>
              ))}
            </select>
            <input required value={chapName} onChange={(e) => setChapName(e.target.value)} placeholder="Chapter Name (e.g. Organic: Amines)" className="input-futuristic" />
            <div className="grid grid-cols-2 gap-3">
              <input type="number" min={1} value={chapNum} onChange={(e) => setChapNum(Number(e.target.value))} placeholder="Chapter #" className="input-futuristic" />
              <input type="number" min={1} value={chapWeight} onChange={(e) => setChapWeight(Number(e.target.value))} placeholder="Weightage Marks" className="input-futuristic" />
            </div>
            <button type="submit" className="btn-primary">Add Chapter</button>
          </form>
        )}
      </div>
    </AdminShell>
  );
};
