import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import {
  ArrowLeft,
  Brain,
  CheckCircle2,
  Flame,
  Play,
  RotateCcw,
  Sparkles,
  Trophy,
  XCircle,
  Zap,
} from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";

const CATEGORY_LABELS: Record<string, string> = {
  logic: "Logic Puzzle",
  pattern: "Pattern Recognition",
  memory: "Memory Challenge",
  number_shape: "Number & Shape",
  riddle: "Riddle",
  spatial: "Spatial Reasoning",
  observation: "Observation",
  trivia: "General Trivia",
  creative: "Creative Thinking",
};

export const BrainBreakPage: React.FC = () => {
  const toast = useToast();
  const [hub, setHub] = useState<any>(null);
  const [difficulty, setDifficulty] = useState<number>(0);
  const [targetCount, setTargetCount] = useState<number>(10);
  const [category, setCategory] = useState<string>("");

  const [session, setSession] = useState<any>(null);
  const [item, setItem] = useState<any>(null);
  const [feedback, setFeedback] = useState<{
    correct: boolean;
    answer: string;
    explanation: string;
  } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [completed, setCompleted] = useState<any>(null);

  const loadHub = () => {
    api.getBrainBreakHub().then(setHub).catch(() => {});
  };

  useEffect(() => {
    loadHub();
  }, []);

  const handleStart = async () => {
    try {
      const s = await api.startBrainBreak({
        difficulty,
        target_questions: targetCount,
        category: category || null,
      });
      setSession(s);
      setItem(s.current_item);
      setFeedback(null);
      setCompleted(null);
    } catch (err: any) {
      toast.push(err.message || "Could not start Brain Break session.", "error");
    }
  };

  const handleAnswer = async (opt: string) => {
    if (!session || !item || submitting || feedback) return;
    setSubmitting(true);
    try {
      const res = await api.answerBrainBreak(session.session_id, item.id, opt);
      setSession((prev: any) => ({
        ...prev,
        score: res.score,
        xp_earned: res.xp_earned,
        streak: res.streak,
        questions_answered: res.questions_answered,
        correct_answers: res.correct_answers,
      }));
      setFeedback({
        correct: res.is_correct,
        answer: res.correct_answer,
        explanation: res.explanation,
      });

      setTimeout(() => {
        if (res.session_status === "completed") {
          setCompleted(res);
          setSession(null);
          setItem(null);
          loadHub();
        } else {
          setFeedback(null);
          setItem(res.next_item);
        }
      }, 1150);
    } catch (err: any) {
      toast.push(err.message || "Could not submit answer.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title="Brain Break – Fun Zone">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between gap-3">
          <Link
            to="/games"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white"
          >
            <ArrowLeft className="w-4 h-4" /> Back to Games Hub
          </Link>
          <span className="text-[11px] px-3 py-1 rounded-full bg-fuchsia-500/15 border border-fuchsia-400/35 text-fuchsia-300 font-semibold">
            Non-Academic Fun Mode
          </span>
        </div>

        {/* COMPLETED SCREEN */}
        {completed && (
          <div className="glass-panel rounded-3xl p-8 text-center space-y-5 border border-fuchsia-400/30">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-fuchsia-500 to-cyan-500 flex items-center justify-center shadow-glow-purple">
              <Trophy className="w-8 h-8 text-white" />
            </div>
            <h2 className="font-display text-3xl font-bold text-white">Brain Refreshed!</h2>
            <p className="text-sm text-slate-300">
              You solved <span className="font-bold text-white">{completed.correct_answers}</span> of{" "}
              <span className="font-bold text-white">{completed.questions_answered}</span> fun challenges.
            </p>
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-2xl bg-white/5 p-4">
                <p className="text-xs text-slate-400">Score</p>
                <p className="font-display text-2xl font-bold text-fuchsia-300">{completed.score}</p>
              </div>
              <div className="rounded-2xl bg-white/5 p-4">
                <p className="text-xs text-slate-400">Best Streak</p>
                <p className="font-display text-2xl font-bold text-orange-400">{completed.max_streak}×</p>
              </div>
              <div className="rounded-2xl bg-white/5 p-4">
                <p className="text-xs text-slate-400">XP Earned</p>
                <p className="font-display text-2xl font-bold text-amber-300">+{completed.xp_earned}</p>
              </div>
            </div>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <button onClick={handleStart} className="btn-primary">
                <RotateCcw className="w-4 h-4" /> Play Again
              </button>
              <Link to="/games" className="btn-secondary">
                Return to Games Hub
              </Link>
            </div>
          </div>
        )}

        {/* ACTIVE GAMEPLAY */}
        {session && item && !completed && (
          <div className="space-y-5">
            <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-4 text-sm">
                <span className="font-mono font-bold text-fuchsia-300">
                  {session.questions_answered + (feedback ? 0 : 1)} / {session.target_questions}
                </span>
                <span className="text-white font-semibold">
                  Score: <span className="text-cyan-300 font-mono">{session.score}</span>
                </span>
                <span className="flex items-center gap-1 text-orange-400 font-semibold">
                  <Flame className="w-4 h-4" /> {session.streak}×
                </span>
                <span className="flex items-center gap-1 text-amber-300 font-semibold">
                  <Zap className="w-4 h-4" /> +{session.xp_earned} XP
                </span>
              </div>
              <button
                onClick={() => {
                  setSession(null);
                  setItem(null);
                  loadHub();
                }}
                className="btn-secondary text-xs py-1.5 px-3"
              >
                Exit
              </button>
            </div>

            <AnimatePresence mode="wait">
              <motion.div
                key={item.id}
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="glass-panel rounded-3xl p-6 sm:p-8 border border-fuchsia-400/25 space-y-6"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] uppercase tracking-wider font-semibold px-3 py-1 rounded-full bg-fuchsia-500/20 text-fuchsia-200 border border-fuchsia-400/30">
                    {CATEGORY_LABELS[item.category] || item.category}
                  </span>
                  <span className="text-[11px] px-2.5 py-1 rounded-full bg-white/5 text-slate-300">
                    {item.difficulty === 1 ? "Easy" : item.difficulty === 2 ? "Medium" : "Hard"} ·{" "}
                    {item.question_format.replace("_", " ")}
                  </span>
                </div>

                <h2 className="font-display text-xl sm:text-2xl font-bold text-white leading-snug">
                  {item.prompt}
                </h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {item.options.map((opt: string) => (
                    <button
                      key={opt}
                      disabled={submitting || Boolean(feedback)}
                      onClick={() => handleAnswer(opt)}
                      className="p-4 rounded-2xl border border-white/15 bg-white/5 hover:bg-fuchsia-500/20 hover:border-fuchsia-400 text-left text-sm font-medium text-white transition"
                    >
                      {opt}
                    </button>
                  ))}
                </div>

                {feedback && (
                  <div
                    className={`rounded-2xl p-4 border flex items-start gap-3 text-sm ${
                      feedback.correct
                        ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-200"
                        : "bg-orange-500/15 border-orange-400/35 text-orange-200"
                    }`}
                  >
                    {feedback.correct ? (
                      <CheckCircle2 className="w-5 h-5 shrink-0" />
                    ) : (
                      <XCircle className="w-5 h-5 shrink-0" />
                    )}
                    <div>
                      <p className="font-semibold">
                        {feedback.correct ? "Clever answer!" : `Answer: ${feedback.answer}`}
                      </p>
                      <p className="text-xs opacity-90 mt-0.5">{feedback.explanation}</p>
                    </div>
                  </div>
                )}
              </motion.div>
            </AnimatePresence>
          </div>
        )}

        {/* SETUP / LOBBY */}
        {!session && !completed && (
          <div className="space-y-6">
            <div className="glass-panel rounded-3xl p-6 sm:p-8 border border-fuchsia-400/30 bg-gradient-to-br from-fuchsia-600/15 via-navy-900/80 to-cyan-600/15 space-y-5">
              <div className="flex items-start gap-4">
                <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-fuchsia-500 to-cyan-400 flex items-center justify-center shadow-glow-purple shrink-0">
                  <Brain className="w-7 h-7 text-white" />
                </div>
                <div>
                  <h2 className="font-display text-2xl sm:text-3xl font-bold text-white">
                    Brain Break – Fun Zone
                  </h2>
                  <p className="text-sm text-slate-300 mt-1">
                    Take a relaxing break from exam prep! Zero CBSE syllabus questions — only riddles,
                    visual &amp; letter patterns, logic puzzles, memory teasers, spatial reasoning, and fun trivia.
                  </p>
                </div>
              </div>

              {hub && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                  <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                    <p className="text-[11px] text-slate-400">Total Puzzles</p>
                    <p className="font-display text-xl font-bold text-white">{hub.total_items}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                    <p className="text-[11px] text-slate-400">Unseen for You</p>
                    <p className="font-display text-xl font-bold text-cyan-300">{hub.unseen_items}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                    <p className="text-[11px] text-slate-400">Best Score</p>
                    <p className="font-display text-xl font-bold text-fuchsia-300">{hub.best_score}</p>
                  </div>
                  <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                    <p className="text-[11px] text-slate-400">Completed</p>
                    <p className="font-display text-xl font-bold text-emerald-400">{hub.completed_sessions}</p>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Difficulty</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(Number(e.target.value))}
                    className="input-futuristic"
                  >
                    <option value={0} className="bg-navy-950">Mixed (All Levels)</option>
                    <option value={1} className="bg-navy-950">Easy</option>
                    <option value={2} className="bg-navy-950">Medium</option>
                    <option value={3} className="bg-navy-950">Hard</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Category</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="input-futuristic"
                  >
                    <option value="" className="bg-navy-950">All Fun Categories</option>
                    {(hub?.categories || Object.keys(CATEGORY_LABELS)).map((c: string) => (
                      <option key={c} value={c} className="bg-navy-950">
                        {CATEGORY_LABELS[c] || c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Puzzles per Round</label>
                  <select
                    value={targetCount}
                    onChange={(e) => setTargetCount(Number(e.target.value))}
                    className="input-futuristic"
                  >
                    <option value={5} className="bg-navy-950">5 Puzzles (Quick)</option>
                    <option value={10} className="bg-navy-950">10 Puzzles (Standard)</option>
                    <option value={15} className="bg-navy-950">15 Puzzles (Challenge)</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
                  <Sparkles className="w-4 h-4 text-fuchsia-300" />
                  Repeat-prevention tracks your unseen puzzles across sessions.
                </span>
                <button onClick={handleStart} className="btn-primary px-7 py-3">
                  <Play className="w-4 h-4" /> Start Brain Break
                </button>
              </div>
            </div>

            {hub?.history?.length > 0 && (
              <div className="glass-card p-6">
                <h3 className="font-display font-semibold text-white text-base mb-3">
                  Recent Brain Break Sessions
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="text-slate-400 border-b border-white/10">
                      <tr>
                        <th className="py-2 pr-3">Level</th>
                        <th className="py-2 px-3">Score</th>
                        <th className="py-2 px-3">Solved</th>
                        <th className="py-2 px-3">XP</th>
                        <th className="py-2 pl-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                      {hub.history.map((h: any) => (
                        <tr key={h.id}>
                          <td className="py-2 pr-3 text-slate-200">
                            {h.difficulty === 0 ? "Mixed" : h.difficulty === 1 ? "Easy" : h.difficulty === 2 ? "Medium" : "Hard"}
                          </td>
                          <td className="py-2 px-3 font-mono text-fuchsia-300 font-semibold">{h.score}</td>
                          <td className="py-2 px-3 text-slate-300">
                            {h.correct_answers}/{h.questions_answered}
                          </td>
                          <td className="py-2 px-3 font-mono text-amber-300">+{h.xp_earned}</td>
                          <td className="py-2 pl-3 capitalize text-slate-400">{h.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
};

export default BrainBreakPage;
