import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, Minus, TrendingDown, TrendingUp } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { formatDuration } from "../utils/cn";

export const PerformancePage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getPerformance()
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return (
      <AppShell title="My Performance">
        <div className="glass-card h-80 animate-pulse" />
      </AppShell>
    );
  }

  return (
    <AppShell title="Performance Analytics">
      <div className="space-y-6">
        {/* Top Metrics */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Questions Attempted</p>
            <p className="font-display text-3xl font-bold text-white mt-1">{data.total_questions_attempted}</p>
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Correct Answers</p>
            <p className="font-display text-3xl font-bold text-emerald-400 mt-1">{data.total_questions_correct}</p>
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Incorrect / Partial</p>
            <p className="font-display text-3xl font-bold text-orange-400 mt-1">{data.total_questions_incorrect}</p>
          </div>
          <div className="glass-card p-5">
            <p className="text-xs text-slate-400">Total Exam Time</p>
            <p className="font-display text-3xl font-bold text-electric-400 mt-1">
              {formatDuration(data.total_time_seconds)}
            </p>
          </div>
        </div>

        {/* Attempt Trend Line Chart */}
        <div className="glass-card p-6">
          <h3 className="font-display font-semibold text-white text-lg mb-1">Score Progression Across Attempts</h3>
          <p className="text-xs text-slate-400 mb-5">
            Trend verdicts are only generated when at least 2 tests exist in the same subject.
          </p>
          {data.trend_series.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.trend_series}>
                  <CartesianGrid stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                  <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
                  <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0d1230",
                      border: "1px solid rgba(255,255,255,0.12)",
                      borderRadius: "12px",
                      color: "#fff",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="percentage"
                    stroke="#38bdf8"
                    strokeWidth={3}
                    dot={{ r: 5, fill: "#a855f7", stroke: "#fff", strokeWidth: 2 }}
                    name="Score %"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-sm text-slate-400 py-12 text-center">
              Complete practice tests to unlock your performance trend chart.
            </p>
          )}
        </div>

        {/* Subject Trend Verdicts */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {data.subject_trends.map((st: any) => (
            <div key={st.subject_id} className="glass-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="font-display font-semibold text-white">{st.subject_name}</h4>
                {st.verdict === "improving" ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-400">
                    <TrendingUp className="w-3.5 h-3.5" /> Improving ({st.delta_percentage >= 0 ? "+" : ""}{st.delta_percentage}%)
                  </span>
                ) : st.verdict === "declining" ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-orange-400">
                    <TrendingDown className="w-3.5 h-3.5" /> Declining ({st.delta_percentage}%)
                  </span>
                ) : st.verdict === "steady" ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-electric-400">
                    <Minus className="w-3.5 h-3.5" /> Steady
                  </span>
                ) : (
                  <span className="text-[11px] text-slate-400">Need 2+ tests for trend</span>
                )}
              </div>
              <p className="text-xs text-slate-400">
                Attempts: {st.attempts} · Latest: <span className="text-white font-medium">{st.latest_percentage}%</span> · Avg:{" "}
                <span className="text-white font-medium">{st.average_percentage}%</span>
              </p>
            </div>
          ))}
        </div>

        {/* Weak & Strong Chapters */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="glass-card p-6">
            <h3 className="font-display font-semibold text-white mb-4 flex items-center gap-2">
              <TrendingDown className="w-4 h-4 text-orange-400" /> Weak Chapters (&lt; 60%)
            </h3>
            {data.weak_areas.length > 0 ? (
              <div className="space-y-3">
                {data.weak_areas.map((c: any) => (
                  <div key={c.chapter_id} className="rounded-xl bg-white/5 p-3.5 flex justify-between items-center text-sm">
                    <div>
                      <p className="text-white font-medium">{c.chapter_name}</p>
                      <p className="text-xs text-slate-400">{c.subject_name} · {c.questions_correct}/{c.questions_attempted} correct</p>
                    </div>
                    <span className="font-mono font-bold text-orange-400">{c.average_percentage}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-400">No weak chapters flagged yet.</p>
            )}
          </div>

          <div className="glass-card p-6">
            <h3 className="font-display font-semibold text-white mb-4 flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-emerald-400" /> Strong Chapters (&ge; 75%)
            </h3>
            {data.strong_areas.length > 0 ? (
              <div className="space-y-3">
                {data.strong_areas.map((c: any) => (
                  <div key={c.chapter_id} className="rounded-xl bg-white/5 p-3.5 flex justify-between items-center text-sm">
                    <div>
                      <p className="text-white font-medium">{c.chapter_name}</p>
                      <p className="text-xs text-slate-400">{c.subject_name} · {c.questions_correct}/{c.questions_attempted} correct</p>
                    </div>
                    <span className="font-mono font-bold text-emerald-400">{c.average_percentage}%</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-400">Keep practising to build mastery in your chapters!</p>
            )}
          </div>
        </div>

        {/* Repeated Mistakes */}
        {data.repeated_mistakes.length > 0 && (
          <div className="glass-card p-6">
            <h3 className="font-display font-semibold text-white mb-4 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-400" /> Repeated Mistakes
            </h3>
            <div className="space-y-3">
              {data.repeated_mistakes.map((m: any) => (
                <div key={m.question_id} className="rounded-xl bg-amber-500/10 border border-amber-400/20 p-4 text-xs sm:text-sm">
                  <p className="text-white font-medium">{m.question_text}</p>
                  <p className="text-amber-300 mt-1 text-xs">
                    {m.subject_name} · {m.chapter_name} · Attempted {m.attempt_count}× · Latest score: {m.last_score_pct}%
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
};
