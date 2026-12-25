import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Clock, Info, Layers, Play, RefreshCw, Sparkles } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { SplitFlapText } from "../components/animations/SplitFlapText";
import { api } from "../api/endpoints";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import type { ChapterItem, Subject } from "../types";

const SELECTION_MODES = [
  { id: "full_syllabus", label: "Full Syllabus" },
  { id: "chapter", label: "Chapter-wise Test" },
  { id: "topic", label: "Topic-wise Test" },
  { id: "pyq", label: "Previous-Year Practice" },
  { id: "custom", label: "Custom Test" },
];

const QUESTION_TYPES = [
  { id: "mcq", label: "1-Mark MCQs" },
  { id: "short", label: "Short Answer (2M)" },
  { id: "descriptive", label: "Descriptive (3M/5M)" },
  { id: "numerical", label: "Numerical" },
  { id: "case_based", label: "Case-based (4M)" },
];

const MARKS_CHOICES = [1, 2, 3, 4, 5];

export const TestGeneratorPage: React.FC = () => {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const [statusLabel, setStatusLabel] = useState("SELECT YOUR SUBJECT");

  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [subjectId, setSubjectId] = useState<number>(Number(params.get("subjectId")) || 0);
  const [chapters, setChapters] = useState<ChapterItem[]>([]);
  const [selectionMode, setSelectionMode] = useState("full_syllabus");
  const [attemptMode, setAttemptMode] = useState<"fresh" | "revision">(
    params.get("mode") === "revision" ? "revision" : "fresh"
  );
  const [chapterId, setChapterId] = useState<number | null>(null);
  const [topicId, setTopicId] = useState<number | null>(null);
  const [difficulty, setDifficulty] = useState("mixed");
  const [questionTypes, setQuestionTypes] = useState<string[]>([]);
  const [marksFilter, setMarksFilter] = useState<number[]>([]);
  const [numQuestions, setNumQuestions] = useState(5);
  const [targetMarks, setTargetMarks] = useState<number | null>(null);
  const [isTimed, setIsTimed] = useState(true);
  const [durationMinutes, setDurationMinutes] = useState<number>(20);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getSubjects().then((list) => {
      setSubjects(list);
      if (!subjectId && list.length > 0) {
        setSubjectId(list[0].id);
      }
    });
  }, []);

  useEffect(() => {
    if (!subjectId) {
      setStatusLabel("SELECT YOUR SUBJECT");
      return;
    }
    api.getCurriculum(subjectId).then((res) => {
      setChapters(res.chapters);
      setChapterId(null);
      setTopicId(null);
      setStatusLabel(res.chapters.length > 0 ? "SYLLABUS LOADED" : "SELECT YOUR SUBJECT");
    });
  }, [subjectId]);

  useEffect(() => {
    if (chapterId) {
      setStatusLabel("CHAPTER SELECTED");
    } else if (chapters.length > 0 && subjectId) {
      setStatusLabel(selectionMode === "full_syllabus" ? "READY TO BEGIN" : "SYLLABUS LOADED");
    }
  }, [chapterId, selectionMode, chapters.length, subjectId]);

  const selectedChapter = chapters.find((c) => c.id === chapterId);
  const selectedSubject = subjects.find((s) => s.id === subjectId);
  const availableCount = selectedSubject?.available_questions ?? 0;
  const noQuestionsAtAll = selectedSubject !== undefined && availableCount === 0;

  const toggleType = (id: string) =>
    setQuestionTypes((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const toggleMark = (m: number) =>
    setMarksFilter((prev) => (prev.includes(m) ? prev.filter((x) => x !== m) : [...prev, m]));

  const handleGenerate = async () => {
    setError("");
    if (numQuestions < 1) {
      setError("Please request at least 1 question.");
      return;
    }
    setGenerating(true);
    try {
      const created = await api.generateTest({
        subject_id: subjectId,
        selection_mode: selectionMode,
        chapter_id: selectionMode === "chapter" || selectionMode === "topic" || selectionMode === "custom" ? chapterId : null,
        topic_id: selectionMode === "topic" ? topicId : null,
        attempt_mode: attemptMode,
        difficulty,
        question_types: questionTypes,
        marks_filter: marksFilter,
        num_questions: numQuestions,
        target_total_marks: targetMarks,
        is_timed: isTimed,
        duration_minutes: isTimed ? durationMinutes : null,
      });
      toast.push(`Generated "${created.title}" (${created.total_marks} marks)`, "success");
      navigate(`/exam/${created.id}`);
    } catch (err: any) {
      setError(err.message || "Could not generate test with these filters.");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <AppShell title="Intelligent Test Generator">
      <div className="max-w-4xl mx-auto space-y-6">
        <div
          className="glass-card p-5 border border-electric-400/25 flex flex-col gap-3"
          data-testid="syllabus-split-flap"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <p className="text-[11px] uppercase tracking-widest text-electric-400 font-semibold mb-2">
                Test Setup Heading
              </p>
              <SplitFlapText
                text="CBSE CLASS 12 TEST SETUP"
                size="md"
                accent="blue"
                triggerKey="test-setup-heading"
                reducedMotion={Boolean(user?.profile?.reduced_motion)}
              />
            </div>
            <span className="text-xs px-3 py-1 rounded-full bg-white/5 border border-white/10 text-slate-300 self-start">
              {chapters.length > 0 ? `${chapters.length} chapters loaded` : "Loading syllabus..."}
            </span>
          </div>
          <div className="pt-2 border-t border-white/10 flex flex-wrap items-center gap-3">
            <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Syllabus Status:
            </span>
            <SplitFlapText
              text={statusLabel}
              size="sm"
              accent={statusLabel === "READY TO BEGIN" ? "emerald" : statusLabel === "CHAPTER SELECTED" ? "purple" : "blue"}
              triggerKey={`syl-${statusLabel}`}
              reducedMotion={Boolean(user?.profile?.reduced_motion)}
            />
          </div>
        </div>

        <div className="glass-card p-6 border-l-4 border-l-electric-500 flex items-start gap-3">
          <Info className="w-5 h-5 text-electric-400 shrink-0 mt-0.5" />
          <div className="text-xs sm:text-sm text-slate-300 leading-relaxed">
            Tests are generated strictly from the administrator-verified CBSE Class 12 question bank.
            Current seeded items are clearly marked <span className="font-mono text-amber-300">[DEMO]</span> until verified CBSE PDFs are imported via Admin Console.
          </div>
        </div>

        {noQuestionsAtAll && (
          <div className="rounded-2xl bg-amber-500/15 border border-amber-400/40 px-5 py-3.5 text-sm text-amber-200">
            <strong>No approved questions exist in {selectedSubject?.name} yet.</strong>{" "}
            Import verified CBSE question papers in the Admin Console to enable tests for this subject.
          </div>
        )}

        {error && (
          <div className="rounded-2xl bg-orange-500/15 border border-orange-500/40 px-5 py-3.5 text-sm text-orange-200">
            {error}
          </div>
        )}

        <div className="glass-card p-6 space-y-6">
          {/* Subject + Attempt Mode */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                1. Subject (Class 12)
              </label>
              <select
                value={subjectId}
                onChange={(e) => setSubjectId(Number(e.target.value))}
                className="input-futuristic"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id} className="bg-navy-950">
                    {s.name} ({s.verified_cbse_questions ?? 0} CBSE · {s.demo_questions ?? 0} DEMO · {s.available_questions} total)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                2. Question Repetition Mode
              </label>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setAttemptMode("fresh")}
                  className={`px-3 py-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                    attemptMode === "fresh"
                      ? "bg-electric-500/20 border-electric-400 text-white shadow-glow"
                      : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                  }`}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  Fresh Test (Shuffled)
                </button>
                <button
                  type="button"
                  onClick={() => setAttemptMode("revision")}
                  className={`px-3 py-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                    attemptMode === "revision"
                      ? "bg-purple-500/25 border-neon-purple text-white shadow-glow-purple"
                      : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                  }`}
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Revision Test
                </button>
              </div>
            </div>
          </div>

          {/* Selection Mode */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              3. Test Selection
            </label>
            <div className="flex flex-wrap gap-2">
              {SELECTION_MODES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setSelectionMode(m.id)}
                  className={`px-4 py-2 rounded-xl border text-xs font-medium transition ${
                    selectionMode === m.id
                      ? "bg-electric-500/25 border-electric-400 text-white"
                      : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          {/* Chapter & Topic */}
          {(selectionMode === "chapter" || selectionMode === "topic" || selectionMode === "custom") && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Chapter</label>
                <select
                  value={chapterId || ""}
                  onChange={(e) => {
                    setChapterId(e.target.value ? Number(e.target.value) : null);
                    setTopicId(null);
                  }}
                  className="input-futuristic"
                >
                  <option value="" className="bg-navy-950">All Chapters</option>
                  {chapters.map((c) => (
                    <option key={c.id} value={c.id} className="bg-navy-950">
                      Ch {c.chapter_number}: {c.name} ({c.question_count} question(s))
                    </option>
                  ))}
                </select>
              </div>
              {selectionMode === "topic" && (
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Topic</label>
                  <select
                    value={topicId || ""}
                    onChange={(e) => setTopicId(e.target.value ? Number(e.target.value) : null)}
                    className="input-futuristic"
                    disabled={!selectedChapter}
                  >
                    <option value="" className="bg-navy-950">Select Topic</option>
                    {(selectedChapter?.topics || []).map((t) => (
                      <option key={t.id} value={t.id} className="bg-navy-950">
                        {t.name} ({t.question_count} questions)
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          )}

          {/* Question Types & Marks */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Question Types (optional)
              </label>
              <div className="flex flex-wrap gap-2">
                {QUESTION_TYPES.map((qt) => (
                  <button
                    key={qt.id}
                    type="button"
                    onClick={() => toggleType(qt.id)}
                    className={`px-3 py-1.5 rounded-lg border text-xs transition ${
                      questionTypes.includes(qt.id)
                        ? "bg-neon-purple/25 border-neon-purple text-white"
                        : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                    }`}
                  >
                    {qt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Marks Filter (optional)
              </label>
              <div className="flex flex-wrap gap-2">
                {MARKS_CHOICES.map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => toggleMark(m)}
                    className={`w-12 py-1.5 rounded-lg border text-xs font-semibold transition ${
                      marksFilter.includes(m)
                        ? "bg-emerald-500/25 border-emerald-400 text-white"
                        : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                    }`}
                  >
                    {m}M
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Difficulty, Count, Target Marks, Timer */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2 border-t border-white/10">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Difficulty</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="input-futuristic"
              >
                <option value="mixed" className="bg-navy-950">Mixed</option>
                <option value="easy" className="bg-navy-950">Easy</option>
                <option value="medium" className="bg-navy-950">Medium</option>
                <option value="hard" className="bg-navy-950">Hard</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">No. of Questions</label>
              <input
                type="number"
                min={1}
                max={35}
                value={numQuestions}
                onChange={(e) => setNumQuestions(Math.max(1, Number(e.target.value)))}
                className="input-futuristic"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Max Total Marks (opt)</label>
              <input
                type="number"
                min={1}
                max={80}
                value={targetMarks ?? ""}
                onChange={(e) => setTargetMarks(e.target.value ? Number(e.target.value) : null)}
                placeholder="Auto"
                className="input-futuristic"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-electric-400" /> Timer
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setIsTimed((t) => !t)}
                  className={`px-3 py-2 rounded-xl border text-xs font-semibold shrink-0 ${
                    isTimed ? "bg-electric-500/20 border-electric-400 text-white" : "bg-white/5 border-white/10 text-slate-400"
                  }`}
                >
                  {isTimed ? "Timed" : "Untimed"}
                </button>
                {isTimed && (
                  <input
                    type="number"
                    min={5}
                    max={180}
                    value={durationMinutes}
                    onChange={(e) => setDurationMinutes(Math.max(5, Number(e.target.value)))}
                    className="input-futuristic"
                    title="Minutes"
                  />
                )}
              </div>
            </div>
          </div>

          <div className="pt-3 flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Layers className="w-4 h-4 text-electric-400" />
              {attemptMode === "fresh"
                ? "Generates your exact requested question count (matching questions repeat if needed)."
                : "Prioritises previously incorrect/partial questions and repeats matching questions if needed."}
            </div>
            <button onClick={handleGenerate} disabled={generating || !subjectId} className="btn-primary px-7 py-3">
              <Play className="w-4 h-4" />
              {generating ? "Generating..." : "Start Examination"}
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
};
