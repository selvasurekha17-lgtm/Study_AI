import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Atom,
  BookOpen,
  Code2,
  Dna,
  FlaskConical,
  Play,
  Sigma,
} from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { SubjectCard3D } from "../components/three/SubjectCard3D";
import { AgentRelay } from "../components/animations/AgentRelay";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/endpoints";
import type { Subject } from "../types";

const ICON_MAP: Record<string, React.FC<{ className?: string }>> = {
  Atom,
  FlaskConical,
  Sigma,
  Dna,
  Code2,
  BookOpen,
};

export const SubjectsPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [selectedSlug, setSelectedSlug] = useState<string>("physics");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getSubjects()
      .then((list) => {
        setSubjects(list);
        if (list.length > 0 && !list.some((s) => s.slug === selectedSlug)) {
          setSelectedSlug(list[0].slug);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell title="CBSE Class 12 Subjects">
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
          <div>
            <h2 className="font-display text-2xl font-bold text-white">Choose Your Subject</h2>
            <p className="text-sm text-slate-400">
              Exclusively CBSE Class 12 curriculum. Organic Chemistry topics are organised within Chemistry.
            </p>
          </div>
          <span className="text-xs px-3 py-1 rounded-full bg-electric-500/10 border border-electric-400/25 text-electric-400 font-medium self-start">
            Class 12 · 6 Core Subjects
          </span>
        </div>

        {/* Interactive AgentRelay Subject Signal Hub */}
        <AgentRelay
          selectedId={selectedSlug}
          onSelect={(agentId) => setSelectedSlug(agentId)}
          reducedMotion={Boolean(user?.profile?.reduced_motion)}
        />

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div key={i} className="glass-card h-64 animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {subjects.map((s) => {
              const Icon = ICON_MAP[s.icon_name] || BookOpen;
              const pct = s.completion_percentage || 0;
              const isSelected = s.slug === selectedSlug;
              return (
                <div
                  key={s.id}
                  onClick={() => setSelectedSlug(s.slug)}
                  className={`rounded-2xl transition-all duration-300 cursor-pointer ${
                    isSelected ? "ring-2 ring-offset-2 ring-offset-navy-950 scale-[1.01]" : "opacity-95 hover:opacity-100"
                  }`}
                  style={isSelected ? { boxShadow: `0 0 28px ${s.accent_color}44`, borderColor: s.accent_color } : undefined}
                >
                  <SubjectCard3D
                    accentColor={s.accent_color}
                    className="flex flex-col justify-between h-full"
                  >
                  <div>
                    <div className="flex items-start justify-between mb-4">
                      <div
                        className="w-14 h-14 rounded-2xl flex items-center justify-center border border-white/15"
                        style={{ backgroundColor: `${s.accent_color}22`, color: s.accent_color }}
                      >
                        <Icon className="w-7 h-7" />
                      </div>
                      <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-slate-300">
                        Code {s.code}
                      </span>
                    </div>

                    <h3 className="font-display text-2xl font-bold text-white mb-1">{s.name}</h3>
                    <p className="text-xs text-slate-400 line-clamp-2 mb-5">{s.description}</p>

                    <div className="space-y-3 mb-5">
                      <div className="flex justify-between text-xs">
                        <span className="text-slate-400">Verified CBSE / Demo</span>
                        <span className="font-semibold text-white">
                          <span className="text-emerald-400">{s.verified_cbse_questions ?? 0} CBSE</span>
                          <span className="text-slate-500 mx-1">·</span>
                          <span className="text-amber-300">{s.demo_questions ?? 0} DEMO</span>
                        </span>
                      </div>
                      <div className="flex justify-between text-xs">
                        <span className="text-slate-400">Available Questions</span>
                        <span className={`font-semibold ${s.available_questions > 0 ? "text-electric-400" : "text-orange-400"}`}>
                          {s.available_questions} (repetition allowed)
                        </span>
                      </div>
                      <div className="flex justify-between text-xs">
                        <span className="text-slate-400">Previous Performance</span>
                        <span className="font-semibold text-emerald-400">
                          {s.previous_performance !== null && s.previous_performance !== undefined
                            ? `${s.previous_performance}%`
                            : "No attempts yet"}
                        </span>
                      </div>
                      <div>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-slate-400">Completion</span>
                          <span className="font-semibold text-slate-200">{pct}%</span>
                        </div>
                        <div className="h-2 rounded-full bg-white/10 overflow-hidden">
                          <div
                            className="h-full rounded-full transition-all duration-700"
                            style={{ width: `${Math.min(100, pct)}%`, backgroundColor: s.accent_color }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedSlug(s.slug);
                      navigate(`/practice-tests?subjectId=${s.id}`);
                    }}
                    className="btn-primary w-full py-2.5 text-sm"
                  >
                    <Play className="w-4 h-4" />
                    Start Test
                  </button>
                  </SubjectCard3D>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
};
