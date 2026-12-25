import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Award, Clock, Gamepad2, Lock, Play, Trophy, Zap } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { SubjectCard3D } from "../components/three/SubjectCard3D";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";
import type { AchievementItem, GameHubStatus } from "../types";
import { formatDuration } from "../utils/cn";

export const GamesHubPage: React.FC = () => {
  const navigate = useNavigate();
  const toast = useToast();
  const [games, setGames] = useState<GameHubStatus[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [achievements, setAchievements] = useState<AchievementItem[]>([]);
  const [startingId, setStartingId] = useState<number | null>(null);

  const loadHub = () => {
    api.getGamesHub().then((res) => {
      setGames(res.games);
      setHistory(res.history);
      setAchievements(res.achievements);
    });
  };

  useEffect(() => {
    loadHub();
  }, []);

  // Tick cooldown timers locally every second for smooth UI countdown
  useEffect(() => {
    const t = setInterval(() => {
      setGames((prev) =>
        prev.map((g) => {
          if (g.cooldown_remaining_seconds > 0) {
            const next = g.cooldown_remaining_seconds - 1;
            return { ...g, cooldown_remaining_seconds: next, is_locked: next > 0 };
          }
          return g;
        })
      );
    }, 1000);
    return () => clearInterval(t);
  }, []);

  const handleStart = async (subjectId: number) => {
    setStartingId(subjectId);
    try {
      const session = await api.startGame(subjectId);
      navigate(`/games/play/${subjectId}`, { state: { session } });
    } catch (err: any) {
      toast.push(err.message || "Unable to start game session.", "error");
      loadHub();
    } finally {
      setStartingId(null);
    }
  };

  return (
    <AppShell title="Formula Challenge Games">
      <div className="space-y-8">
        <div className="glass-card p-6 border-l-4 border-l-neon-purple flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-2xl font-bold text-white flex items-center gap-2">
              <Gamepad2 className="w-6 h-6 text-neon-purple" />
              Subject-Based Formula Sprints
            </h2>
            <p className="text-sm text-slate-400 mt-1">
              Each sprint lasts <span className="text-white font-semibold">5 minutes</span> with adaptive difficulty &amp; XP rewards.
              A <span className="text-amber-300 font-semibold">1-hour server-enforced cooldown</span> activates after each session so games never distract from board prep.
            </p>
          </div>
        </div>

        {/* Game Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {games.map((g) => (
            <SubjectCard3D key={g.subject_id} accentColor={g.accent_color}>
              <div className="flex items-start justify-between mb-3">
                <span className="text-[11px] uppercase tracking-wider font-semibold text-slate-400">
                  {g.subject_name}
                </span>
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-white/5 border border-white/10 text-slate-300">
                  5 min sprint
                </span>
              </div>
              <h3 className="font-display text-2xl font-bold text-white mb-1">{g.game_name}</h3>
              <p className="text-xs text-slate-400 mb-5">{g.available_items} curated challenges available</p>

              {g.is_locked ? (
                <div className="rounded-xl bg-amber-500/10 border border-amber-400/30 p-3 flex items-center justify-between text-xs text-amber-200">
                  <span className="flex items-center gap-1.5 font-medium">
                    <Lock className="w-3.5 h-3.5" /> Cooldown Active
                  </span>
                  <span className="font-mono font-bold">{formatDuration(g.cooldown_remaining_seconds)}</span>
                </div>
              ) : (
                <button
                  disabled={startingId === g.subject_id || g.available_items === 0}
                  onClick={() => handleStart(g.subject_id)}
                  className="btn-primary w-full py-2.5 text-sm"
                >
                  <Play className="w-4 h-4" />
                  {g.active_session_id ? "Resume Sprint" : "Play Now"}
                </button>
              )}
            </SubjectCard3D>
          ))}
        </div>

        {/* Achievements */}
        <div className="glass-card p-6">
          <h3 className="font-display font-bold text-white text-lg mb-4 flex items-center gap-2">
            <Trophy className="w-5 h-5 text-amber-400" /> Achievements &amp; Badges
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {achievements.map((a) => (
              <div
                key={a.id}
                className={`rounded-2xl p-4 border transition ${
                  a.unlocked
                    ? "bg-gradient-to-br from-amber-500/15 to-purple-500/10 border-amber-400/40"
                    : "bg-white/[0.03] border-white/10 opacity-60"
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <Award className={`w-6 h-6 ${a.unlocked ? "text-amber-400" : "text-slate-600"}`} />
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    {a.rarity} · +{a.xp_reward} XP
                  </span>
                </div>
                <p className="font-semibold text-white text-sm">{a.title}</p>
                <p className="text-xs text-slate-400 mt-1">{a.description}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Game History */}
        {history.length > 0 && (
          <div className="glass-card p-6">
            <h3 className="font-display font-semibold text-white text-lg mb-4 flex items-center gap-2">
              <Zap className="w-4 h-4 text-electric-400" /> Recent Game Sessions
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs text-slate-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-4">Game</th>
                    <th className="py-2 px-3">Subject</th>
                    <th className="py-2 px-3">Score</th>
                    <th className="py-2 px-3">XP</th>
                    <th className="py-2 px-3">Accuracy</th>
                    <th className="py-2 pl-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {history.map((h) => (
                    <tr key={h.id}>
                      <td className="py-2.5 pr-4 font-medium text-white">{h.game_name}</td>
                      <td className="py-2.5 px-3 text-slate-300">{h.subject_name}</td>
                      <td className="py-2.5 px-3 font-mono text-electric-400 font-semibold">{h.score}</td>
                      <td className="py-2.5 px-3 font-mono text-amber-300">+{h.xp_earned}</td>
                      <td className="py-2.5 px-3 text-slate-300">
                        {h.correct_answers}/{h.questions_answered}
                      </td>
                      <td className="py-2.5 pl-3 capitalize text-xs text-slate-400">{h.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
};
