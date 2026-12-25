import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  RefreshCw,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "../components/layout/AppShell";
import { CelebrationBanner } from "../components/ui/CelebrationBanner";
import { AnimatedCounter } from "../components/ui/AnimatedCounter";
import { LoadingScreen } from "../components/ui/LoadingScreen";
import { SplitFlapText } from "../components/animations/SplitFlapText";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/endpoints";
import type { TestResults } from "../types";
import { formatDuration } from "../utils/cn";

export const TestResultsPage: React.FC = () => {
  const { testId } = useParams();
  const { user } = useAuth();
  const [results, setResults] = useState<TestResults | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getTestResults(Number(testId))
      .then(setResults)
      .finally(() => setLoading(false));
  }, [testId]);

  if (loading || !results) {
    return <LoadingScreen message="Calculating strict rubric evaluation..." />;
  }

  return (
    <AppShell title="Examination Results">
      <div className="space-y-6">
        {/* Animation 2: SplitFlapText Score Reveal using REAL backend marks */}
        <div
          className="glass-card p-6 border border-emerald-400/25 space-y-4"
          data-testid="score-reveal-flap"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-2">
              <p className="text-[11px] uppercase tracking-widest text-emerald-400 font-semibold">
                Your Final Score
              </p>
              <SplitFlapText
                text="TEST COMPLETED"
                size="md"
                accent="emerald"
                triggerKey={`done-${results.test_id}`}
                reducedMotion={Boolean(user?.profile?.reduced_motion)}
              />
            </div>
            <div className="space-y-1.5">
              <p className="text-[11px] uppercase tracking-widest text-electric-400 font-semibold">
                Score Reveal
              </p>
              <SplitFlapText
                text={`${results.obtained_marks}/${results.total_marks} ${results.percentage.toFixed(0)}%`}
                size="lg"
                accent={results.percentage >= 80 ? "emerald" : results.percentage >= 50 ? "blue" : "amber"}
                triggerKey={`score-${results.test_id}-${results.obtained_marks}`}
                reducedMotion={Boolean(user?.profile?.reduced_motion)}
              />
            </div>
          </div>
          <div className="pt-2 border-t border-white/10">
            <SplitFlapText
              text="PERFORMANCE ANALYSIS"
              size="sm"
              accent="purple"
              triggerKey={`analysis-${results.test_id}`}
              reducedMotion={Boolean(user?.profile?.reduced_motion)}
            />
          </div>
        </div>

        <CelebrationBanner
          tier={results.motivational_tier}
          percentage={results.percentage}
          improvementDelta={results.improvement_delta}
        />

        {results.ai_status && !results.ai_status.configured && (
          <div className="rounded-2xl border border-amber-400/30 bg-amber-500/10 px-5 py-3.5 text-xs sm:text-sm text-amber-200 flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-300 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-amber-100">External AI API Not Configured: </span>
              {results.ai_status.message} Descriptive answers below were scored using the local deterministic CBSE rubric (not an external LLM).
            </div>
          </div>
        )}

        {(results.pending_review_mcq_count ?? 0) > 0 && (
          <div className="rounded-2xl border border-cyan-400/35 bg-cyan-500/10 px-5 py-3.5 text-xs sm:text-sm text-cyan-100 flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-cyan-300 shrink-0 mt-0.5" />
            <div>
              <strong>{results.pending_review_mcq_count} MCQ(s) pending official answer key:</strong>{" "}
              Your selections were saved accurately. These questions are <strong>NOT marked wrong</strong> — they are awaiting official CBSE answer keys to be imported or approved by an administrator.
            </div>
          </div>
        )}

        {/* KPI Grid */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Marks Obtained</p>
            <div className="font-display text-2xl font-bold text-white mt-1">
              <AnimatedCounter value={results.obtained_marks} decimals={1} /> / {results.total_marks}
            </div>
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Percentage</p>
            <div className="font-display text-2xl font-bold text-electric-400 mt-1">
              <AnimatedCounter value={results.percentage} decimals={1} suffix="%" />
            </div>
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">MCQs (Right / Wrong)</p>
            <div className="font-display text-2xl font-bold mt-1">
              <span className="text-emerald-400">{results.correct_mcq_count}</span>
              <span className="text-slate-500 mx-1">/</span>
              <span className="text-orange-400">{results.incorrect_mcq_count}</span>
            </div>
            {((results.unanswered_mcq_count ?? 0) > 0 || (results.pending_review_mcq_count ?? 0) > 0) && (
              <p className="text-[11px] text-slate-400 mt-1">
                {(results.pending_review_mcq_count ?? 0) > 0 && (
                  <span className="text-cyan-300 mr-2">{results.pending_review_mcq_count} pending key</span>
                )}
                {(results.unanswered_mcq_count ?? 0) > 0 && (
                  <span>{results.unanswered_mcq_count} unanswered</span>
                )}
              </p>
            )}
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Descriptive Marks</p>
            <div className="font-display text-2xl font-bold text-neon-purple mt-1">
              {results.descriptive_marks_obtained} / {results.descriptive_marks_total}
            </div>
          </div>
          <div className="glass-card p-5 col-span-2 lg:col-span-1">
            <p className="text-xs text-slate-400 flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" /> Time Taken
            </p>
            <div className="font-display text-2xl font-bold text-white mt-1">
              {formatDuration(results.time_taken_seconds)}
            </div>
          </div>
        </div>

        {/* Chapter Performance Chart */}
        {results.chapter_performance.length > 0 && (
          <div className="glass-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <h3 className="font-display font-semibold text-white text-lg">
                Chapter-wise Breakdown ({results.subject_name})
              </h3>
              <Link
                to={`/practice-tests?subjectId=${results.subject_id}&mode=revision`}
                className="btn-secondary text-xs py-2 px-3.5"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Revision Test for Weak Points
              </Link>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={results.chapter_performance}>
                  <XAxis dataKey="chapter_name" stroke="#94a3b8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0d1230",
                      border: "1px solid rgba(255,255,255,0.12)",
                      borderRadius: "12px",
                      color: "#fff",
                    }}
                  />
                  <Bar dataKey="percentage" fill="#a855f7" radius={[8, 8, 0, 0]} name="Score %" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {/* Detailed Question-by-Question Review */}
        <div className="space-y-4">
          <h3 className="font-display font-bold text-white text-xl">Detailed Marking-Scheme Review</h3>
          {results.questions.map((q, idx) => (
            <div key={q.test_question_id ?? `${q.question_id}-${idx}`} className="glass-card p-6 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-white/10">
                <div className="space-y-1 flex-1 min-w-[220px]">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-semibold text-electric-400">Q{idx + 1}</span>
                    <span className="text-slate-400">{q.chapter_name}</span>
                    <span className="px-2 py-0.5 rounded bg-white/5 text-slate-300 capitalize">
                      {q.question_type.replace("_", " ")}
                    </span>
                    {q.answer_key_source && q.answer_key_source !== "NONE" && (
                      <span
                        className={`px-2 py-0.5 rounded border font-semibold ${
                          q.answer_key_source === "OFFICIAL"
                            ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/30"
                            : q.answer_key_source === "ADMIN_VERIFIED"
                            ? "bg-cyan-500/15 text-cyan-300 border-cyan-400/30"
                            : q.answer_key_source === "AI_GENERATED"
                            ? "bg-purple-500/15 text-purple-300 border-purple-400/35"
                            : "bg-amber-500/15 text-amber-300 border-amber-400/30"
                        }`}
                      >
                        {q.answer_key_source === "OFFICIAL"
                          ? "Key: Official CBSE"
                          : q.answer_key_source === "ADMIN_VERIFIED"
                          ? "Key: Admin Verified"
                          : q.answer_key_source === "AI_GENERATED"
                          ? `Key: AI-Generated${q.answer_key_confidence ? ` (${Math.round(q.answer_key_confidence * 100)}%)` : ""}`
                          : "Key: Pending Review"}
                      </span>
                    )}
                    {q.evaluation_source_label && (
                      <span className="px-2 py-0.5 rounded bg-electric-500/15 text-electric-300 border border-electric-400/25">
                        {q.evaluation_source_label}
                      </span>
                    )}
                    {q.needs_manual_review && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-400/35">
                        <AlertTriangle className="w-3 h-3" /> Flagged for Manual Review
                      </span>
                    )}
                  </div>
                  <p className="text-white font-medium text-sm sm:text-base">{q.question_text}</p>
                </div>
                <div className="text-right shrink-0">
                  <div
                    className={`font-display text-xl font-bold ${
                      q.awarded_marks >= q.max_marks
                        ? "text-emerald-400"
                        : q.awarded_marks > 0
                        ? "text-amber-300"
                        : "text-orange-400"
                    }`}
                  >
                    {q.awarded_marks} / {q.max_marks}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Confidence: {Math.round(q.confidence * 100)}%
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs sm:text-sm">
                <div className="rounded-xl bg-navy-950/70 border border-white/10 p-4">
                  <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1.5">
                    Your Answer
                  </p>
                  <p className="text-slate-200 whitespace-pre-wrap">{q.student_answer}</p>
                </div>
                <div className="rounded-xl bg-emerald-500/5 border border-emerald-500/20 p-4">
                  <p className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold mb-1.5">
                    Official Expected Answer
                  </p>
                  <p className="text-slate-200 whitespace-pre-wrap">{q.expected_answer || "See marking points below."}</p>
                </div>
              </div>

              {/* Correct & Missing Concepts Identified */}
              {((q.correct_points_identified?.length || 0) > 0 || (q.missing_points?.length || 0) > 0) && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-emerald-500/5 border border-emerald-500/20 p-3.5">
                    <p className="font-semibold text-emerald-300 mb-1.5">Correct Concepts Identified</p>
                    {q.correct_points_identified && q.correct_points_identified.length > 0 ? (
                      <ul className="list-disc list-inside space-y-1 text-slate-200">
                        {q.correct_points_identified.map((c, ci) => <li key={ci}>{c}</li>)}
                      </ul>
                    ) : (
                      <p className="text-slate-500">None fully demonstrated.</p>
                    )}
                  </div>
                  <div className="rounded-xl bg-orange-500/5 border border-orange-500/20 p-3.5">
                    <p className="font-semibold text-orange-300 mb-1.5">Missing Concepts</p>
                    {q.missing_points && q.missing_points.length > 0 ? (
                      <ul className="list-disc list-inside space-y-1 text-slate-200">
                        {q.missing_points.map((m, mi) => <li key={mi}>{m}</li>)}
                      </ul>
                    ) : (
                      <p className="text-emerald-400">All required rubric concepts covered!</p>
                    )}
                  </div>
                </div>
              )}

              {/* Rubric Point Breakdown */}
              {q.point_results.length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-slate-300">Rubric Scoring Points</p>
                  {q.point_results.map((pr, pIdx) => (
                    <div
                      key={pIdx}
                      className={`rounded-xl px-3.5 py-2.5 border text-xs flex items-start justify-between gap-3 ${
                        pr.achieved
                          ? "bg-emerald-500/10 border-emerald-500/25"
                          : pr.awarded_marks > 0
                          ? "bg-amber-500/10 border-amber-500/25"
                          : "bg-orange-500/10 border-orange-500/25"
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        {pr.achieved ? (
                          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                        ) : (
                          <XCircle className="w-4 h-4 text-orange-400 shrink-0 mt-0.5" />
                        )}
                        <div>
                          <p className="font-medium text-white">{pr.description}</p>
                          <p className="text-slate-300 mt-0.5">{pr.feedback}</p>
                        </div>
                      </div>
                      <span className="font-mono font-semibold text-white shrink-0">
                        {pr.awarded_marks}/{pr.max_marks}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {q.incorrect_concepts.length > 0 && (
                <div className="rounded-xl bg-orange-500/10 border border-orange-500/25 px-4 py-2.5 text-xs text-orange-200">
                  <span className="font-semibold">Mistakes / Deductions: </span>
                  {q.incorrect_concepts.join(" · ")}
                </div>
              )}

              <p className="text-xs text-slate-400 leading-relaxed">
                <span className="font-semibold text-slate-300">Explanation: </span>
                {q.explanation}
              </p>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap justify-between gap-3 pt-2">
          <Link to="/recommendations" className="btn-secondary text-sm">
            View Updated Study Plan
          </Link>
          <Link to="/dashboard" className="btn-primary text-sm">
            Back to Dashboard <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>
    </AppShell>
  );
};
