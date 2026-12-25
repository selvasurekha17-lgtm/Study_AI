import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ClipboardList } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { formatDuration } from "../utils/cn";

export const TestHistoryPage: React.FC = () => {
  const [tests, setTests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .listTests()
      .then(setTests)
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell title="Test History">
      <div className="glass-card p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h2 className="font-display font-bold text-white text-xl flex items-center gap-2">
            <ClipboardList className="w-5 h-5 text-electric-400" />
            All Practice Examinations
          </h2>
          <Link to="/practice-tests" className="btn-primary text-xs py-2 px-4">
            New Practice Test
          </Link>
        </div>

        {loading ? (
          <div className="h-40 animate-pulse bg-white/5 rounded-2xl" />
        ) : tests.length === 0 ? (
          <p className="text-sm text-slate-400 py-8 text-center">
            No tests taken yet. Start your first test from the Practice Tests page.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-slate-400 border-b border-white/10">
                <tr>
                  <th className="py-2.5 pr-4">Test Title</th>
                  <th className="py-2.5 px-3">Subject</th>
                  <th className="py-2.5 px-3">Mode</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Score</th>
                  <th className="py-2.5 px-3">Time</th>
                  <th className="py-2.5 pl-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {tests.map((t) => (
                  <tr key={t.id} className="hover:bg-white/5 transition">
                    <td className="py-3 pr-4 font-medium text-white">{t.title}</td>
                    <td className="py-3 px-3 text-slate-300">{t.subject_name}</td>
                    <td className="py-3 px-3 capitalize text-xs text-slate-400">{t.attempt_mode}</td>
                    <td className="py-3 px-3">
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full capitalize ${
                          t.status === "evaluated"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : "bg-electric-500/15 text-electric-300"
                        }`}
                      >
                        {t.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="py-3 px-3 font-mono text-white">
                      {t.status === "evaluated" ? `${t.percentage}% (${t.obtained_marks}/${t.total_marks})` : "—"}
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-400">
                      {t.time_taken_seconds ? formatDuration(t.time_taken_seconds) : "—"}
                    </td>
                    <td className="py-3 pl-3 text-right">
                      <Link
                        to={t.status === "evaluated" ? `/results/${t.id}` : `/exam/${t.id}`}
                        className="text-xs font-semibold text-electric-400 hover:underline inline-flex items-center gap-1"
                      >
                        {t.status === "evaluated" ? "Results" : "Resume"}
                        <ArrowRight className="w-3 h-3" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppShell>
  );
};
