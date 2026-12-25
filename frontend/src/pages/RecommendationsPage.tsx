import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calendar, CheckCircle2, Circle, Compass, Play, RefreshCw } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";

export const RecommendationsPage: React.FC = () => {
  const navigate = useNavigate();
  const toast = useToast();
  const [recs, setRecs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    api
      .getRecommendations()
      .then(setRecs)
      .finally(() => setLoading(false));
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const updated = await api.refreshRecommendations();
      setRecs(updated);
      toast.push("Weekly study plan regenerated from your latest performance.", "success");
    } finally {
      setRefreshing(false);
    }
  };

  const handleToggle = async (id: number) => {
    const res = await api.toggleRecommendation(id);
    setRecs((prev) => prev.map((r) => (r.id === id ? { ...r, is_completed: res.is_completed } : r)));
  };

  const priorityBadge = (p: string) =>
    p === "high"
      ? "bg-orange-500/20 text-orange-300 border-orange-400/35"
      : p === "medium"
      ? "bg-electric-500/20 text-electric-300 border-electric-400/35"
      : "bg-emerald-500/20 text-emerald-300 border-emerald-400/35";

  return (
    <AppShell title="AI Study Recommendations">
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 glass-card p-6">
          <div>
            <h2 className="font-display text-2xl font-bold text-white flex items-center gap-2">
              <Compass className="w-6 h-6 text-electric-400" />
              Personalised Weekly Study Plan
            </h2>
            <p className="text-sm text-slate-400 mt-1">
              Dynamically built from your weak topics, recorded scores, and daily study time preference.
            </p>
          </div>
          <button onClick={handleRefresh} disabled={refreshing} className="btn-secondary text-sm shrink-0">
            <RefreshCw className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`} />
            Refresh Plan
          </button>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="glass-card h-36 animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {recs.map((r) => (
              <div
                key={r.id}
                className={`glass-card p-5 space-y-3 border ${
                  r.is_completed ? "opacity-65 border-emerald-500/25" : "border-white/10"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <button
                    onClick={() => handleToggle(r.id)}
                    className="flex items-start gap-2.5 text-left"
                  >
                    {r.is_completed ? (
                      <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                    ) : (
                      <Circle className="w-5 h-5 text-slate-500 hover:text-electric-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <h3 className={`font-display font-semibold text-base ${r.is_completed ? "line-through text-slate-400" : "text-white"}`}>
                        {r.title}
                      </h3>
                      <div className="flex flex-wrap items-center gap-2 mt-1 text-[11px]">
                        <span className={`px-2 py-0.5 rounded-full border capitalize ${priorityBadge(r.priority)}`}>
                          {r.priority} priority
                        </span>
                        <span className="text-slate-400 capitalize">{r.recommendation_type}</span>
                        {r.suggested_day && (
                          <span className="inline-flex items-center gap-1 text-slate-300">
                            <Calendar className="w-3 h-3" /> {r.suggested_day} · {r.suggested_minutes}m
                          </span>
                        )}
                      </div>
                    </div>
                  </button>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed pl-7">{r.description}</p>

                <div className="pl-7 pt-1">
                  <button
                    onClick={() => navigate(`/practice-tests?subjectId=${r.subject_id}&mode=revision`)}
                    className="text-xs font-semibold text-electric-400 hover:text-white inline-flex items-center gap-1"
                  >
                    <Play className="w-3 h-3" /> Practise {r.subject_name} Now
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
};
