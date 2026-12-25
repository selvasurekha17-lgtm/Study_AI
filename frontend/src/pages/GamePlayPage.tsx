import React, { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, Clock, Flame, XCircle, Zap } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { GameCompletionModal } from "../components/ui/GameCompletionModal";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";
import { formatDuration } from "../utils/cn";

export const GamePlayPage: React.FC = () => {
  const { subjectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const toast = useToast();
  const { user } = useAuth();

  const [session, setSession] = useState<any>(location.state?.session || null);
  const [remaining, setRemaining] = useState<number>(session?.remaining_seconds ?? 300);
  const [item, setItem] = useState<any>(session?.current_item || null);
  const [feedback, setFeedback] = useState<{ correct: boolean; answer: string; explanation: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [finished, setFinished] = useState<any>(null);

  useEffect(() => {
    if (!session) {
      api
        .startGame(Number(subjectId))
        .then((s) => {
          setSession(s);
          setRemaining(s.remaining_seconds);
          setItem(s.current_item);
        })
        .catch((err) => {
          toast.push(err.message, "error");
          navigate("/games");
        });
    }
  }, [subjectId]);

  useEffect(() => {
    if (!session || finished) return;
    const t = setInterval(() => {
      setRemaining((r) => {
        if (r <= 1) {
          clearInterval(t);
          handleFinish();
          return 0;
        }
        return r - 1;
      });
    }, 1000);
    return () => clearInterval(t);
  }, [session, finished]);

  const handleAnswer = async (opt: string) => {
    if (!session || !item || submitting || finished) return;
    setSubmitting(true);
    try {
      const res = await api.answerGame(session.session_id, item.id, opt);
      setRemaining(res.remaining_seconds);
      setSession((prev: any) => ({
        ...prev,
        score: res.score,
        xp_earned: res.xp_earned,
        streak: res.streak,
        difficulty: res.difficulty,
      }));
      if (res.session_status !== "active") {
        setFinished({
          game_name: session.game_name,
          score: res.score,
          xp_earned: res.xp_earned,
          cooldown_until: res.cooldown_until,
          newly_unlocked_achievements: res.newly_unlocked_achievements || [],
        });
        return;
      }
      setFeedback({
        correct: res.is_correct,
        answer: res.correct_answer,
        explanation: res.explanation,
      });
      setTimeout(() => {
        setFeedback(null);
        setItem(res.next_item);
      }, 950);
    } catch (err: any) {
      toast.push(err.message, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleFinish = async () => {
    if (!session || finished) return;
    try {
      const res = await api.finishGame(session.session_id);
      setFinished(res);
    } catch {
      navigate("/games");
    }
  };

  if (finished) {
    return (
      <AppShell title={finished.game_name}>
        <GameCompletionModal
          gameName={finished.game_name}
          score={finished.score ?? 0}
          xpEarned={finished.xp_earned ?? 0}
          questionsAnswered={finished.questions_answered ?? session?.questions_answered ?? 0}
          correctAnswers={finished.correct_answers ?? session?.correct_answers ?? 0}
          timeTakenSeconds={finished.time_taken_seconds ?? Math.max(0, 300 - remaining)}
          achievements={finished.newly_unlocked_achievements || []}
          cooldownActive={true}
          cooldownLabel={`1-hour server-enforced cooldown is now active for ${finished.game_name}.`}
          onBackToGames={() => navigate("/games")}
          reducedMotion={Boolean(user?.profile?.reduced_motion)}
        />
      </AppShell>
    );
  }

  if (!session || !item) {
    return (
      <AppShell title="Formula Sprint">
        <div className="glass-card h-64 animate-pulse" />
      </AppShell>
    );
  }

  return (
    <AppShell title={`${session.game_name} — ${session.subject_name}`}>
      <div className="max-w-3xl mx-auto space-y-6">
        {/* Live HUD */}
        <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-1.5 text-electric-400 font-mono font-bold text-lg">
              <Clock className="w-5 h-5" />
              {formatDuration(remaining)}
            </div>
            <div className="text-sm text-white font-semibold">
              Score: <span className="text-electric-400 font-mono">{session.score}</span>
            </div>
            <div className="flex items-center gap-1 text-sm text-amber-300 font-semibold">
              <Zap className="w-4 h-4" /> +{session.xp_earned} XP
            </div>
            <div className="flex items-center gap-1 text-sm text-orange-400 font-semibold">
              <Flame className="w-4 h-4" /> {session.streak}×
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs px-2.5 py-1 rounded-full bg-purple-500/20 text-purple-300 font-semibold">
              Level {session.difficulty}
            </span>
            <button onClick={handleFinish} className="btn-secondary text-xs py-1.5 px-3">
              End Sprint
            </button>
          </div>
        </div>

        {/* Challenge Card */}
        <AnimatePresence mode="wait">
          <motion.div
            key={item.id}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            className="glass-panel rounded-3xl p-8 border border-white/15 space-y-6"
          >
            <span className="inline-block text-[11px] uppercase tracking-widest font-semibold text-neon-purple bg-purple-500/15 px-3 py-1 rounded-full">
              {item.category}
            </span>
            <h2 className="font-display text-2xl font-bold text-white leading-snug">{item.prompt}</h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {item.options.map((opt: string) => (
                <button
                  key={opt}
                  disabled={submitting || Boolean(feedback)}
                  onClick={() => handleAnswer(opt)}
                  className="p-4 rounded-2xl border border-white/15 bg-white/5 hover:bg-electric-500/20 hover:border-electric-400 text-left text-sm font-medium text-white transition"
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
                {feedback.correct ? <CheckCircle2 className="w-5 h-5 shrink-0" /> : <XCircle className="w-5 h-5 shrink-0" />}
                <div>
                  <p className="font-semibold">
                    {feedback.correct ? "Spot on!" : `Correct answer: ${feedback.answer}`}
                  </p>
                  <p className="text-xs opacity-90 mt-0.5">{feedback.explanation}</p>
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </AppShell>
  );
};
