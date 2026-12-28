import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Award,
  BarChart3,
  BookOpen,
  ClipboardCheck,
  Flame,
  Gamepad2,
  Play,
  Sparkles,
  TrendingDown,
  TrendingUp,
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
import { AppShell } from "../components/layout/AppShell";
import { AnimatedCounter } from "../components/ui/AnimatedCounter";
import { CircularProgress } from "../components/ui/CircularProgress";
import { SplitFlapText } from "../components/animations/SplitFlapText";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/endpoints";
import type { DashboardSummary } from "../types";

export const StudentDashboard: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getDashboard()
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return (
      <AppShell title="Dashboard">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass-card h-28 animate-pulse" />
          ))}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title="Student Dashboard">
      <div className="space-y-6">
        {/* Welcome Banner */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-3xl border border-electric-400/25 bg-gradient-to-r from-electric-600/20 via-navy-900/75 to-neon-purple/20 backdrop-blur-xl p-6 md:p-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6"
        >
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-electric-400">
              <Sparkles className="w-3.5 h-3.5" />
              CBSE Class 12 Board Preparation
            </div>
            {user?.full_name && user.full_name.trim().length > 0 ? (
              <div className="pt-1 pb-1" data-testid="dashboard-welcome-flap">
                <SplitFlapText
                  text={`WELCOME, ${user.full_name.trim().split(/\s+/)[0].replace(/[^a-zA-Z'-]/g, "") || user.full_name.trim()}!`}
                  size="lg"
                  accent="blue"
                  triggerKey={`welcome-${user.id}-${user.full_name}`}
                  reducedMotion={Boolean(user.profile?.reduced_motion)}
                />
              </div>
            ) : null}
            <p className="text-sm text-slate-300 max-w-xl">
              {data.recommended_next_test
                ? data.recommended_next_test.reason
                : "Ready for your next focused practice session? Choose a subject to begin."}
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              {data.recommended_next_test && (
                <button
                  onClick={() =>
                    navigate(
                      `/practice-tests?subjectId=${data.recommended_next_test!.subject_id}&mode=${data.recommended_next_test!.attempt_mode}`
                    )
                  }
                  className="btn-primary text-sm"
                >
                  <Play className="w-4 h-4" />
                  Start {data.recommended_next_test.subject_name} Test
                </button>
              )}
              <Link to="/games" className="btn-secondary text-sm">
                <Gamepad2 className="w-4 h-4" />
                Formula Games
              </Link>
              <Link to="/contribute" className="btn-secondary text-sm">
                Contribute a Paper
              </Link>
            </div>
          </div>

          <CircularProgress
            value={data.overall_progress_pct}
            size={128}
            strokeWidth={10}
            color="#38bdf8"
            sublabel="Bank Covered"
          />
        </motion.div>

        {/* Stat Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            {
              label: "Total Tests Attended",
              val: data.total_tests_attended,
              dec: 0,
              suf: "",
              icon: ClipboardCheck,
              color: "text-electric-400",
              bg: "bg-electric-500/15",
            },
            {
              label: "Average Score",
              val: data.average_score,
              dec: 1,
              suf: "%",
              icon: BarChart3,
              color: "text-neon-purple",
              bg: "bg-purple-500/15",
            },
            {
              label: "Highest Score",
              val: data.highest_score,
              dec: 1,
              suf: "%",
              icon: Award,
              color: "text-emerald-400",
              bg: "bg-emerald-500/15",
            },
            {
              label: "Current Streak",
              val: data.current_streak_days,
              dec: 0,
              suf: " days",
              icon: Flame,
              color: "text-orange-400",
              bg: "bg-orange-500/15",
            },
          ].map((stat, idx) => {
            const Icon = stat.icon;
            return (
              <motion.div
                key={stat.label}
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.06 }}
                className="glass-card glass-card-hover p-5 flex items-center justify-between"
              >
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-1.5">{stat.label}</p>
                  <div className="font-display text-3xl font-bold text-white">
                    <AnimatedCounter value={stat.val} decimals={stat.dec} suffix={stat.suf} />
                  </div>
                </div>
                <div className={`w-11 h-11 rounded-2xl ${stat.bg} flex items-center justify-center ${stat.color}`}>
                  <Icon className="w-5 h-5" />
                </div>
              </motion.div>
            );
          })}
        </div>

        {/* Chart + Weak/Strong Subjects */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 glass-card p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display font-semibold text-white text-lg">Subject Performance</h3>
              <Link to="/performance" className="text-xs text-electric-400 hover:text-white inline-flex items-center gap-1">
                Full analytics <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
            {data.subject_performance.length > 0 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.subject_performance}>
                    <XAxis dataKey="subject_name" stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0d1230",
                        border: "1px solid rgba(255,255,255,0.12)",
                        borderRadius: "12px",
                        color: "#fff",
                      }}
                    />
                    <Bar dataKey="average_percentage" radius={[8, 8, 0, 0]} name="Avg Score %">
                      {data.subject_performance.map((entry) => (
                        <Cell key={entry.subject_id} fill={entry.accent_color || "#3b82f6"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-64 flex flex-col items-center justify-center text-center text-slate-400">
                <BookOpen className="w-10 h-10 mb-3 text-slate-600" />
                <p className="text-sm font-medium text-slate-300">No evaluated tests yet</p>
                <p className="text-xs mt-1 mb-4">Complete your first practice test to see live subject analytics.</p>
                <Link to="/subjects" className="btn-primary text-xs">Explore Subjects</Link>
              </div>
            )}
          </div>

          <div className="lg:col-span-5 space-y-5">
            <div className="glass-card p-5">
              <div className="flex items-center gap-2 mb-3">
                <TrendingDown className="w-4 h-4 text-orange-400" />
                <h3 className="font-display font-semibold text-white text-sm">Weakest Subjects</h3>
              </div>
              {data.weakest_subjects.length > 0 ? (
                <div className="space-y-2.5">
                  {data.weakest_subjects.map((s) => (
                    <div key={s.subject_id} className="flex items-center justify-between text-sm bg-white/5 rounded-xl px-3.5 py-2.5">
                      <span className="text-slate-200 font-medium">{s.subject_name}</span>
                      <span className="font-mono text-orange-300 font-semibold">{s.average_percentage}%</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">Attend tests to identify subjects needing attention.</p>
              )}
            </div>

            <div className="glass-card p-5">
              <div className="flex items-center gap-2 mb-3">
                <TrendingUp className="w-4 h-4 text-emerald-400" />
                <h3 className="font-display font-semibold text-white text-sm">Strongest Subjects</h3>
              </div>
              {data.strongest_subjects.length > 0 ? (
                <div className="space-y-2.5">
                  {data.strongest_subjects.map((s) => (
                    <div key={s.subject_id} className="flex items-center justify-between text-sm bg-white/5 rounded-xl px-3.5 py-2.5">
                      <span className="text-slate-200 font-medium">{s.subject_name}</span>
                      <span className="font-mono text-emerald-400 font-semibold">{s.average_percentage}%</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">Your top-performing subjects will appear here.</p>
              )}
            </div>
          </div>
        </div>

        {/* Recently Attended Tests */}
        <div className="glass-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-display font-semibold text-white text-lg">Recently Attended Tests</h3>
            <Link to="/history" className="text-xs text-electric-400 hover:text-white inline-flex items-center gap-1">
              View all history <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {data.recent_tests.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2.5 pr-4">Test</th>
                    <th className="py-2.5 px-3">Subject</th>
                    <th className="py-2.5 px-3">Mode</th>
                    <th className="py-2.5 px-3">Marks</th>
                    <th className="py-2.5 px-3">Score</th>
                    <th className="py-2.5 pl-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {data.recent_tests.map((t) => (
                    <tr key={t.id} className="hover:bg-white/5 transition">
                      <td className="py-3 pr-4 font-medium text-white">{t.title}</td>
                      <td className="py-3 px-3 text-slate-300">{t.subject_name}</td>
                      <td className="py-3 px-3 capitalize text-xs text-slate-400">{t.attempt_mode}</td>
                      <td className="py-3 px-3 font-mono text-slate-200">{t.obtained_marks}/{t.total_marks}</td>
                      <td className="py-3 px-3">
                        <span
                          className={`font-semibold ${
                            t.percentage >= 81
                              ? "text-emerald-400"
                              : t.percentage >= 61
                              ? "text-electric-400"
                              : "text-orange-400"
                          }`}
                        >
                          {t.percentage}%
                        </span>
                      </td>
                      <td className="py-3 pl-3 text-right">
                        <Link to={`/results/${t.id}`} className="text-xs font-medium text-electric-400 hover:underline">
                          Review
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-slate-400">You haven&apos;t completed any tests yet. Head to Subjects or Practice Tests to begin!</p>
          )}
        </div>
      </div>
    </AppShell>
  );
};
