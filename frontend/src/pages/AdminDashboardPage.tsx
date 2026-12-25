import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileUp,
  Plus,
  Shield,
  Users,
  XCircle,
} from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";
import type { ChapterItem, Subject } from "../types";

type AdminTab = "overview" | "students" | "pdf" | "questions" | "flagged" | "curriculum";

export const AdminDashboardPage: React.FC = () => {
  const toast = useToast();
  const [tab, setTab] = useState<AdminTab>("overview");
  const [overview, setOverview] = useState<any>(null);
  const [students, setStudents] = useState<any[]>([]);
  const [papers, setPapers] = useState<any[]>([]);
  const [questions, setQuestions] = useState<any[]>([]);
  const [flagged, setFlagged] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<ChapterItem[]>([]);

  // PDF upload form state
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pdfTitle, setPdfTitle] = useState("");
  const [pdfSubjectId, setPdfSubjectId] = useState<number>(0);
  const [pdfChapterId, setPdfChapterId] = useState<number>(0);
  const [pdfYear, setPdfYear] = useState(2024);
  const [pdfRef, setPdfRef] = useState("");
  const [uploading, setUploading] = useState(false);
  const [importingDir, setImportingDir] = useState(false);

  // Add Chapter form state
  const [chapSubjId, setChapSubjId] = useState<number>(0);
  const [chapName, setChapName] = useState("");
  const [chapNum, setChapNum] = useState(1);
  const [chapWeight, setChapWeight] = useState(6);

  const loadAll = async () => {
    try {
      const [ov, stu, pap, qs, fl, subjs] = await Promise.all([
        api.adminOverview(),
        api.adminStudents(),
        api.adminPapers(),
        api.adminQuestions(),
        api.adminFlaggedEvaluations(),
        api.getSubjects(),
      ]);
      setOverview(ov);
      setStudents(stu);
      setPapers(pap);
      setQuestions(qs);
      setFlagged(fl);
      setSubjects(subjs);
      if (subjs.length > 0 && !pdfSubjectId) {
        setPdfSubjectId(subjs[0].id);
        setChapSubjId(subjs[0].id);
      }
    } catch (err: any) {
      toast.push(err.message || "Admin data failed to load.", "error");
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
      toast.push(`Extracted ${res.questions_extracted} question(s) (${res.duplicates_flagged} duplicate flagged).`, "success");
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
    const val = window.prompt(`Enter teacher-reviewed marks (0 to ${maxMarks}):`, String(maxMarks / 2));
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

  const tabs: { id: AdminTab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "students", label: `Students (${students.length})` },
    { id: "pdf", label: "PDF Ingestion" },
    { id: "questions", label: `Question Bank (${questions.length})` },
    { id: "flagged", label: `Flagged Evals (${flagged.length})` },
    { id: "curriculum", label: "Curriculum" },
  ];

  return (
    <AppShell title="Administrator Console">
      <div className="space-y-6">
        <div className="flex items-center gap-2 text-xs text-amber-300 bg-amber-500/10 border border-amber-400/25 rounded-2xl px-4 py-3">
          <Shield className="w-4 h-4 shrink-0" />
          Protected admin workspace. Question papers are uploaded, reviewed, deduplicated, and approved exclusively by administrators.
        </div>

        <div className="flex flex-wrap gap-2">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
                tab === t.id
                  ? "bg-electric-500/25 border-electric-400 text-white shadow-glow"
                  : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* OVERVIEW */}
        {tab === "overview" && overview && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Registered Students", val: overview.total_students },
                { label: "Approved Questions", val: overview.approved_questions },
                { label: "Pending Review", val: overview.pending_review_questions },
                { label: "Flagged Evaluations", val: overview.flagged_evaluations },
                { label: "Tests Evaluated", val: overview.total_tests_evaluated },
                { label: "Avg Platform Score", val: `${overview.average_platform_score}%` },
                { label: "Papers Uploaded", val: overview.question_papers_uploaded },
                { label: "Duplicates Flagged", val: overview.duplicate_flagged_questions },
              ].map((m) => (
                <div key={m.label} className="glass-card p-5">
                  <p className="text-xs text-slate-400">{m.label}</p>
                  <p className="font-display text-2xl font-bold text-white mt-1">{m.val}</p>
                </div>
              ))}
            </div>

            <div className="glass-card p-6">
              <h3 className="font-display font-semibold text-white mb-3">Recent Audit Activity</h3>
              <div className="space-y-2 text-xs">
                {overview.recent_activity.map((a: any) => (
                  <div key={a.id} className="flex justify-between items-center py-2 border-b border-white/5 text-slate-300">
                    <span>
                      <span className="font-mono text-electric-400">{a.action}</span> on {a.entity_type} #{a.entity_id}
                    </span>
                    <span className="text-slate-500">{a.created_at?.slice(0, 19).replace("T", " ")}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* STUDENTS */}
        {tab === "students" && (
          <div className="glass-card p-6 overflow-x-auto">
            <h3 className="font-display font-semibold text-white mb-4 flex items-center gap-2">
              <Users className="w-5 h-5 text-electric-400" /> Registered Students
            </h3>
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-slate-400 border-b border-white/10">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 px-3">Email</th>
                  <th className="py-2 px-3">Tests</th>
                  <th className="py-2 px-3">Avg Score</th>
                  <th className="py-2 px-3">XP</th>
                  <th className="py-2 pl-3">Streak</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {students.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 pr-4 font-medium text-white">{s.full_name}</td>
                    <td className="py-2.5 px-3 text-slate-400 font-mono text-xs">{s.email}</td>
                    <td className="py-2.5 px-3 text-slate-200">{s.tests_attended}</td>
                    <td className="py-2.5 px-3 text-emerald-400 font-semibold">{s.average_score}%</td>
                    <td className="py-2.5 px-3 text-amber-300">{s.total_xp}</td>
                    <td className="py-2.5 pl-3 text-slate-300">{s.streak_days}d</td>
                  </tr>
                ))}
              </tbody>
            </table>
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
                <input
                  type="number"
                  value={pdfYear}
                  onChange={(e) => setPdfYear(Number(e.target.value))}
                  className="input-futuristic"
                  placeholder="Year"
                />
                <input
                  value={pdfRef}
                  onChange={(e) => setPdfRef(e.target.value)}
                  className="input-futuristic"
                  placeholder="Source Reference"
                />
              </div>
              <input
                type="file"
                required
                accept=".pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                className="input-futuristic text-xs"
              />
              <button type="submit" disabled={uploading} className="btn-primary w-full py-2.5">
                {uploading ? "Extracting & Checking Duplicates..." : "Upload & Process PDF"}
              </button>
            </form>

            <div className="lg:col-span-6 glass-card p-6 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-display font-semibold text-white text-lg">Uploaded Paper Registry</h3>
                <button
                  type="button"
                  disabled={importingDir}
                  onClick={handleImportDataDir}
                  className="btn-secondary text-xs py-1.5 px-3"
                >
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
                      {p.subject_name} · {p.questions_count} questions · Status: <span className="capitalize text-emerald-300">{p.extraction_status}</span>
                    </p>
                  </div>
                ))}
              </div>
            </div>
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
                      <button
                        onClick={() => handleModerateQuestion(q.id, "approved")}
                        className="px-3 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-xs font-semibold inline-flex items-center gap-1"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                      </button>
                    )}
                    {q.status !== "rejected" && (
                      <button
                        onClick={() => handleModerateQuestion(q.id, "rejected")}
                        className="px-3 py-1.5 rounded-lg bg-orange-500/15 text-orange-300 border border-orange-400/30 text-xs font-semibold inline-flex items-center gap-1"
                      >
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
                    <button
                      onClick={() => handleResolveFlagged(ev.evaluation_id, ev.max_marks)}
                      className="btn-primary text-xs py-2 px-4 shrink-0 self-start"
                    >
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
            <input
              required
              value={chapName}
              onChange={(e) => setChapName(e.target.value)}
              placeholder="Chapter Name (e.g. Organic: Amines)"
              className="input-futuristic"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                type="number"
                min={1}
                value={chapNum}
                onChange={(e) => setChapNum(Number(e.target.value))}
                placeholder="Chapter #"
                className="input-futuristic"
              />
              <input
                type="number"
                min={1}
                value={chapWeight}
                onChange={(e) => setChapWeight(Number(e.target.value))}
                placeholder="Weightage Marks"
                className="input-futuristic"
              />
            </div>
            <button type="submit" className="btn-primary">Add Chapter</button>
          </form>
        )}
      </div>
    </AppShell>
  );
};
