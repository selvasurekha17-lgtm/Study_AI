import React, { useEffect } from "react";
import confetti from "canvas-confetti";
import { motion } from "framer-motion";
import { Award, Heart, Sparkles, Star, TrendingUp } from "lucide-react";
import type { MotivationalTier } from "../../types";
import { Trophy3D } from "../three/Trophy3D";

export const CelebrationBanner: React.FC<{
  tier: MotivationalTier;
  percentage: number;
  improvementDelta: number | null;
}> = ({ tier, percentage, improvementDelta }) => {
  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;

    if (tier.celebration_level === "grand_celebration") {
      confetti({
        particleCount: 95,
        spread: 80,
        origin: { y: 0.55 },
        colors: ["#facc15", "#3b82f6", "#a855f7", "#10b981", "#ffffff"],
      });
      const timer = setTimeout(() => {
        confetti({
          particleCount: 55,
          angle: 60,
          spread: 55,
          origin: { x: 0 },
          colors: ["#facc15", "#38bdf8"],
        });
        confetti({
          particleCount: 55,
          angle: 120,
          spread: 55,
          origin: { x: 1 },
          colors: ["#facc15", "#a855f7"],
        });
      }, 450);
      return () => clearTimeout(timer);
    }
    if (tier.celebration_level === "trophy") {
      confetti({ particleCount: 35, spread: 55, origin: { y: 0.6 }, colors: ["#3b82f6", "#a855f7", "#10b981"] });
    }
  }, [tier.celebration_level]);

  const styleMap = {
    gentle: { border: "border-electric-400/30", bg: "from-electric-500/10 to-navy-900/70", icon: Heart, accent: "text-electric-400" },
    progress: { border: "border-cyan-400/30", bg: "from-cyan-500/10 to-navy-900/70", icon: TrendingUp, accent: "text-cyan-400" },
    rising_stars: { border: "border-purple-400/35", bg: "from-purple-500/15 to-navy-900/70", icon: Star, accent: "text-purple-400" },
    trophy: { border: "border-emerald-400/35", bg: "from-emerald-500/15 to-navy-900/70", icon: Award, accent: "text-emerald-400" },
    grand_celebration: { border: "border-amber-400/45", bg: "from-amber-500/15 via-purple-500/15 to-navy-900/70", icon: Sparkles, accent: "text-amber-300" },
  }[tier.celebration_level];

  const Icon = styleMap.icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      className={`rounded-3xl border ${styleMap.border} bg-gradient-to-br ${styleMap.bg} backdrop-blur-xl p-6 md:p-8 flex flex-col md:flex-row items-center gap-6`}
    >
      {(tier.celebration_level === "grand_celebration" || tier.celebration_level === "trophy") && (
        <div className="w-44 shrink-0">
          <Trophy3D variant={tier.celebration_level === "grand_celebration" ? "gold" : "purple"} height={170} />
        </div>
      )}
      <div className="flex-1 text-center md:text-left">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/5 border border-white/10 text-xs font-medium text-slate-300 mb-3">
          <Icon className={`w-3.5 h-3.5 ${styleMap.accent}`} />
          Score Band {tier.range_label}%
        </div>
        <h2 className="font-display text-2xl md:text-3xl font-bold text-white mb-2">
          {tier.message}
        </h2>
        <p className="text-slate-300 text-sm">
          You scored <span className="font-semibold text-white">{percentage.toFixed(1)}%</span> on this CBSE Class 12 evaluation.
          {improvementDelta !== null && (
            <span className={`ml-2 font-semibold ${improvementDelta >= 0 ? "text-emerald-400" : "text-orange-400"}`}>
              ({improvementDelta >= 0 ? "+" : ""}{improvementDelta.toFixed(1)}% vs previous attempt)
            </span>
          )}
        </p>
      </div>
    </motion.div>
  );
};
