import React, { useEffect } from "react";
import confetti from "canvas-confetti";
import { motion } from "motion/react";
import { Award, CheckCircle2, Clock, Lock, RotateCcw, Target, Trophy, XCircle } from "lucide-react";
import { SplitFlapText } from "../animations/SplitFlapText";
import { formatDuration } from "../../utils/cn";

export interface GameCompletionModalProps {
  gameName: string;
  score: number;
  xpEarned?: number;
  questionsAnswered: number;
  correctAnswers: number;
  timeTakenSeconds?: number;
  achievements?: string[];
  cooldownActive?: boolean;
  cooldownLabel?: string;
  onPlayAgain?: () => void;
  onBackToGames: () => void;
  reducedMotion?: boolean;
}

export const GameCompletionModal: React.FC<GameCompletionModalProps> = ({
  gameName,
  score,
  xpEarned = 0,
  questionsAnswered,
  correctAnswers,
  timeTakenSeconds = 0,
  achievements = [],
  cooldownActive = false,
  cooldownLabel = "1-hour cooldown is now active.",
  onPlayAgain,
  onBackToGames,
  reducedMotion = false,
}) => {
  const incorrectAnswers = Math.max(0, questionsAnswered - correctAnswers);
  const accuracyPct =
    questionsAnswered > 0 ? Math.round((correctAnswers / questionsAnswered) * 100) : 0;

  useEffect(() => {
    const sysReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion || sysReduced) return;

    confetti({
      particleCount: 90,
      spread: 78,
      origin: { y: 0.55 },
      colors: ["#38bdf8", "#a855f7", "#34d399", "#fbbf24", "#f472b6"],
    });
    const t = window.setTimeout(() => {
      confetti({
        particleCount: 45,
        angle: 60,
        spread: 55,
        origin: { x: 0.05, y: 0.65 },
        colors: ["#38bdf8", "#fbbf24"],
      });
      confetti({
        particleCount: 45,
        angle: 120,
        spread: 55,
        origin: { x: 0.95, y: 0.65 },
        colors: ["#a855f7", "#34d399"],
      });
    }, 320);
    return () => window.clearTimeout(t);
  }, [reducedMotion]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      data-testid="game-completion-popup"
    >
      <motion.div
        initial={reducedMotion ? { opacity: 1 } : { opacity: 0, scale: 0.9, y: 24 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.28, type: "spring", stiffness: 360, damping: 26 }}
        className="w-full max-w-lg rounded-3xl bg-navy-950/95 border border-electric-400/40 shadow-2xl p-6 sm:p-8 text-center space-y-5"
      >
        <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-amber-400 via-fuchsia-500 to-electric-500 flex items-center justify-center shadow-glow">
          <Trophy className="w-8 h-8 text-white" />
        </div>

        <div className="flex flex-col items-center gap-2">
          <SplitFlapText
            text="GAME COMPLETED!"
            size="md"
            accent="amber"
            triggerKey={`completed-${gameName}-${score}`}
            reducedMotion={reducedMotion}
          />
          <p className="text-xs text-slate-400">{gameName}</p>
        </div>

        <div className="flex justify-center">
          <SplitFlapText
            text={`${score} PTS`}
            size="lg"
            accent="emerald"
            triggerKey={`pts-${score}`}
            reducedMotion={reducedMotion}
          />
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
          <div className="rounded-2xl bg-emerald-500/10 border border-emerald-400/25 p-3">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 mx-auto mb-1" />
            <p className="text-[10px] text-slate-400">Correct</p>
            <p className="font-display text-lg font-bold text-emerald-400">{correctAnswers}</p>
          </div>
          <div className="rounded-2xl bg-orange-500/10 border border-orange-400/25 p-3">
            <XCircle className="w-4 h-4 text-orange-400 mx-auto mb-1" />
            <p className="text-[10px] text-slate-400">Incorrect</p>
            <p className="font-display text-lg font-bold text-orange-400">{incorrectAnswers}</p>
          </div>
          <div className="rounded-2xl bg-cyan-500/10 border border-cyan-400/25 p-3">
            <Target className="w-4 h-4 text-cyan-300 mx-auto mb-1" />
            <p className="text-[10px] text-slate-400">Accuracy</p>
            <p className="font-display text-lg font-bold text-cyan-300">{accuracyPct}%</p>
          </div>
          <div className="rounded-2xl bg-purple-500/10 border border-purple-400/25 p-3">
            <Clock className="w-4 h-4 text-purple-300 mx-auto mb-1" />
            <p className="text-[10px] text-slate-400">Time</p>
            <p className="font-display text-lg font-bold text-purple-200">
              {formatDuration(timeTakenSeconds)}
            </p>
          </div>
        </div>

        {xpEarned > 0 && (
          <p className="text-xs font-semibold text-amber-300">
            +{xpEarned} XP awarded to your profile!
          </p>
        )}

        {achievements.length > 0 && (
          <div className="rounded-xl bg-emerald-500/15 border border-emerald-400/35 px-4 py-2.5 text-xs text-emerald-200 flex items-center justify-center gap-2">
            <Award className="w-4 h-4 shrink-0" />
            <span>Achievements unlocked: {achievements.join(", ")}</span>
          </div>
        )}

        {cooldownActive && (
          <div className="rounded-xl bg-amber-500/10 border border-amber-400/30 px-4 py-2.5 text-xs text-amber-200 flex items-center justify-center gap-2">
            <Lock className="w-4 h-4 shrink-0" />
            <span>{cooldownLabel}</span>
          </div>
        )}

        <div className="flex flex-wrap justify-center gap-3 pt-2">
          {onPlayAgain && !cooldownActive && (
            <button onClick={onPlayAgain} className="btn-primary text-sm px-6">
              <RotateCcw className="w-4 h-4" /> Play Again
            </button>
          )}
          <button onClick={onBackToGames} className="btn-secondary text-sm px-6">
            Back to Games
          </button>
        </div>
      </motion.div>
    </div>
  );
};

export default GameCompletionModal;
