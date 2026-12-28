import React, { useEffect, useState } from "react";
import confetti from "canvas-confetti";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  FileText,
  FileUp,
  Library,
  ShieldAlert,
  Sparkles,
  XCircle,
} from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { fetchAuthorizedBlobUrl } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import type { Subject } from "../types";

const SUPPORTED_SUBJECTS = [
  "Physics",
  "Chemistry",
  "Mathematics",
  "Biology",
  "Computer Science",
  "English",
];

const EXAM_TYPES = [
  "CBSE Board Examination",
  "Model Examination",
  "School Examination",
  "Other",
];

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  pending_review: { label: "Pending Review", cls: "bg-amber-500/20 text-amber-300 border-amber-400/35" },
  under_review: { label: "Under Review", cls: "bg-cyan-500/20 text-cyan-300 border-cyan-400/35" },
  approved: { label: "Approved", cls: "bg-emerald-500/20 text-emerald-300 border-emerald-400/35" },
  rejected: { label: "Rejected", cls: "bg-orange-500/20 text-orange-300 border-orange-400/35" },
};

export const ContributePaperPage: React.FC = () => {
  const { user } = useAuth();
  const toast = useToast();
  const [view, setView] = useState<"upload" | "history" | "repository">("upload");

  // Upload form
  const [subjectName, setSubjectName] = useState("Physics");
  const [academicYear, setAcademicYear] = useState(2025);
  const [examType, setExamType] = useState("CBSE Board Examination");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [lastSubmitted, setLastSubmitted] = useState<any>(null);

  // History & Repository
  const [submissions, setSubmissions] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [repo, setRepo] = useState<any[]>([]);
  const [repoSubj, setRepoSubj] = useState<string>("");
  const [repoYear, setRepoYear] = useState<string>("");
  const [repoExamType, setRepoExamType] = useState<string>("");

  const loadHistory = () => {
    api.myQuestionPaperSubmissions().then(setSubmissions).catch(() => {});
  };

  const loadRepo = () => {
    api
      .listApprovedRepository({
        subject_id: repoSubj ? Number(repoSubj) : undefined,
        academic_year: repoYear ? Number(repoYear) : undefined,
        exam_type: repoExamType || undefined,
      })
      .then(setRepo)
      .catch(() => {});
  };

  useEffect(() => {
    api.getSubjects().then(setSubjects).catch(() => {});
    loadHistory();
  }, []);

  useEffect(() => {
    if (view === "repository") loadRepo();
  }, [view, repoSubj, repoYear, repoExamType]);

  const handleOpenPdf = async (apiPath: string) => {
    try {
      const url = await fetchAuthorizedBlobUrl(apiPath);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err: any) {
      toast.push(err.message || "Unable to open PDF preview.", "error");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setLastSubmitted(null);

    if (!file) {
      setFormError("Please select a valid PDF question paper file.");
      return;
    }
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setFormError("Only PDF question paper files are accepted.");
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      setFormError("PDF file must be 20 MB or smaller.");
      return;
    }

    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("subject_name", subjectName);
      fd.append("academic_year", String(academicYear));
      fd.append("class_level", "12");
      fd.append("exam_type", examType);
      fd.append("title", title.trim());
      fd.append("description", description.trim());

      const res = await api.submitQuestionPaper(fd);
      setLastSubmitted(res);
      setFile(null);
      setTitle("");
      setDescription("");
      loadHistory();
      toast.push("Question paper submitted for admin review!", "success");

      const sysReduced =
        typeof window !== "undefined" &&
        window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      if (!user?.profile?.reduced_motion && !sysReduced) {
        confetti({
          particleCount: 70,
          spread: 70,
          origin: { y: 0.6 },
          colors: ["#38bdf8", "#a855f7", "#34d399"],
        });
      }
    } catch (err: any) {
      setFormError(err.message || "Upload validation failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title="Contribute a Question Paper">
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "upload", label: "Upload Paper", icon: FileUp },
            { id: "history", label: `My Submissions (${submissions.length})`, icon: Clock },
            { id: "repository", label: "Approved Paper Library", icon: Library },
          ].map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setView(tab.id as any)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border inline-flex items-center gap-2 transition ${
                  view === tab.id
                    ? "bg-electric-500/25 border-electric-400 text-white shadow-glow"
                    : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* UPLOAD VIEW */}
        {view === "upload" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <form onSubmit={handleSubmit} className="lg:col-span-8 glass-card p-6 space-y-4">
              <div>
                <h2 className="font-display text-xl font-bold text-white flex items-center gap-2">
                  <FileUp className="w-5 h-5 text-electric-400" /> Contribute a Question Paper
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Help fellow Class 12 students! Every PDF is automatically checked for subject match,
                  unsupported languages, duplicates, and PDF integrity before going to an administrator for approval.
                </p>
              </div>

              {formError && (
                <div
                  role="alert"
                  className="rounded-2xl bg-orange-500/15 border border-orange-400/40 p-4 text-xs sm:text-sm text-orange-200 flex items-start gap-2.5 whitespace-pre-line"
                >
                  <ShieldAlert className="w-5 h-5 shrink-0 text-orange-300 mt-0.5" />
                  <span>{formError}</span>
                </div>
              )}

              {lastSubmitted && (
                <div className="rounded-2xl bg-emerald-500/15 border border-emerald-400/35 p-4 text-xs sm:text-sm text-emerald-100 space-y-1">
                  <p className="font-bold flex items-center gap-2 text-emerald-300">
                    <CheckCircle2 className="w-5 h-5" /> Submission Received!
                  </p>
                  <p>{lastSubmitted.validation_message}</p>
                  <p className="text-[11px] text-emerald-200/80">
                    Status: <strong>Pending Review</strong> · Reference ID #{lastSubmitted.id}
                  </p>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Subject *</label>
                  <select
                    value={subjectName}
                    onChange={(e) => setSubjectName(e.target.value)}
                    className="input-futuristic"
                  >
                    {SUPPORTED_SUBJECTS.map((s) => (
                      <option key={s} value={s} className="bg-navy-950">{s}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Academic Year *</label>
                  <input
                    type="number"
                    min={2010}
                    max={2030}
                    required
                    value={academicYear}
                    onChange={(e) => setAcademicYear(Number(e.target.value))}
                    className="input-futuristic"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Class</label>
                  <input value="Class 12 (CBSE)" disabled className="input-futuristic opacity-70" />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Exam Type *</label>
                  <select
                    value={examType}
                    onChange={(e) => setExamType(e.target.value)}
                    className="input-futuristic"
                  >
                    {EXAM_TYPES.map((t) => (
                      <option key={t} value={t} className="bg-navy-950">{t}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Title (optional)</label>
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder={`e.g. ${subjectName} Pre-Board Set A`}
                    className="input-futuristic"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Question Paper PDF (max 20 MB) *
                </label>
                <input
                  type="file"
                  accept=".pdf,application/pdf"
                  required
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="input-futuristic text-xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Description / Notes (optional)
                </label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optional details about set number, region, or paper source..."
                  className="input-futuristic text-xs"
                />
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                <FileUp className="w-4 h-4" />
                {submitting ? "Validating & Uploading PDF..." : "Submit Question Paper"}
              </button>
            </form>

            <div className="lg:col-span-4 glass-card p-6 space-y-3 text-xs text-slate-300 self-start">
              <h3 className="font-display font-semibold text-white text-sm flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-cyan-400" /> Automatic Validation Checks
              </h3>
              <ul className="space-y-2 list-disc list-inside text-slate-400">
                <li>Supported subjects only: Physics, Chemistry, Mathematics, Biology, Computer Science, English.</li>
                <li>PDF structure, size (&le;20 MB), and magic-byte security checks.</li>
                <li>Content check verifies your PDF matches the selected subject and flags unsupported languages (e.g., Tamil).</li>
                <li>SHA-256 hash &amp; text similarity prevent duplicate uploads.</li>
                <li>Approved papers appear in the central library for all students — never mixed into the official CBSE syllabus.</li>
              </ul>
            </div>
          </div>
        )}

        {/* MY SUBMISSIONS */}
        {view === "history" && (
          <div className="space-y-3">
            {submissions.length === 0 ? (
              <div className="glass-card p-8 text-center text-sm text-slate-400">
                You haven&apos;t contributed any question papers yet.
              </div>
            ) : (
              submissions.map((s) => {
                const badge = STATUS_BADGE[s.submission_status] || STATUS_BADGE.pending_review;
                return (
                  <div key={s.id} className="glass-card p-5 space-y-2">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                          <span className="font-mono text-electric-400 font-semibold">#{s.id}</span>
                          <span className="font-semibold text-white">{s.subject_name}</span>
                          <span className="text-slate-400">· {s.academic_year}</span>
                          <span className="text-slate-400">· {s.exam_type}</span>
                          <span className={`px-2 py-0.5 rounded-full border font-semibold ${badge.cls}`}>
                            {badge.label}
                          </span>
                        </div>
                        <p className="text-sm font-semibold text-white">{s.title}</p>
                        <p className="text-[11px] text-slate-400">
                          Uploaded: {s.created_at?.slice(0, 16).replace("T", " ")} · Validation:{" "}
                          <span className="text-cyan-300">{s.validation_status.replace(/_/g, " ")}</span> (
                          {Math.round((s.validation_confidence || 0) * 100)}%)
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleOpenPdf(s.preview_url)}
                        className="btn-secondary text-xs py-1.5 px-3 inline-flex items-center gap-1.5"
                      >
                        <ExternalLink className="w-3.5 h-3.5" /> View PDF
                      </button>
                    </div>
                    {s.rejection_reason && (
                      <div className="rounded-xl bg-orange-500/10 border border-orange-400/30 px-3.5 py-2 text-xs text-orange-200 flex items-start gap-2">
                        <XCircle className="w-4 h-4 shrink-0 mt-0.5" />
                        <span><strong>Rejection Reason:</strong> {s.rejection_reason}</span>
                      </div>
                    )}
                    {s.validation_status === "needs_manual_review" && s.submission_status === "pending_review" && (
                      <p className="text-[11px] text-amber-300 flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5" /> {s.validation_message}
                      </p>
                    )}
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* APPROVED REPOSITORY */}
        {view === "repository" && (
          <div className="space-y-4">
            <div className="glass-card p-4 flex flex-wrap gap-3 items-center">
              <select
                value={repoSubj}
                onChange={(e) => setRepoSubj(e.target.value)}
                className="input-futuristic w-auto text-xs py-1.5"
              >
                <option value="" className="bg-navy-950">All Subjects</option>
                {subjects.map((s) => (
                  <option key={s.id} value={String(s.id)} className="bg-navy-950">{s.name}</option>
                ))}
              </select>
              <input
                type="number"
                value={repoYear}
                onChange={(e) => setRepoYear(e.target.value)}
                placeholder="Year (e.g. 2025)"
                className="input-futuristic w-36 text-xs py-1.5"
              />
              <select
                value={repoExamType}
                onChange={(e) => setRepoExamType(e.target.value)}
                className="input-futuristic w-auto text-xs py-1.5"
              >
                <option value="" className="bg-navy-950">All Exam Types</option>
                <option value="previous_year" className="bg-navy-950">CBSE Board / PYQ</option>
                <option value="sample_paper" className="bg-navy-950">Model / Sample Paper</option>
                <option value="school_exam" className="bg-navy-950">School Examination</option>
                <option value="supplementary" className="bg-navy-950">Supplementary / Other</option>
              </select>
            </div>

            {repo.length === 0 ? (
              <div className="glass-card p-8 text-center text-sm text-slate-400">
                No approved question papers match the selected filters.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {repo.map((p) => (
                  <div key={p.id} className="glass-card p-5 flex flex-col justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className="font-semibold text-electric-400">{p.subject_name}</span>
                        <span className="font-mono text-slate-400">{p.academic_year}</span>
                      </div>
                      <h3 className="font-semibold text-white text-sm flex items-center gap-2">
                        <FileText className="w-4 h-4 text-neon-purple shrink-0" />
                        {p.title}
                      </h3>
                      <p className="text-[11px] text-slate-400">{p.source_reference}</p>
                    </div>
                    {p.has_pdf && p.download_url && (
                      <button
                        type="button"
                        onClick={() => handleOpenPdf(p.download_url)}
                        className="btn-secondary text-xs py-1.5 px-3 self-start inline-flex items-center gap-1.5"
                      >
                        <Download className="w-3.5 h-3.5" /> Open PDF
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
};

export default ContributePaperPage;
