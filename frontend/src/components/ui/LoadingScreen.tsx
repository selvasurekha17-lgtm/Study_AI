import React from "react";
import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

export const LoadingScreen: React.FC<{ message?: string }> = ({
  message = "Initialising AI ExamPrep...",
}) => (
  <div className="min-h-screen flex flex-col items-center justify-center bg-navy-950 gap-5">
    <motion.div
      animate={{ rotate: 360 }}
      transition={{ repeat: Infinity, duration: 2.2, ease: "linear" }}
      className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-electric-500 to-neon-purple p-[2px] shadow-glow-purple"
    >
      <div className="w-full h-full rounded-2xl bg-navy-950 flex items-center justify-center">
        <Sparkles className="w-7 h-7 text-electric-400" />
      </div>
    </motion.div>
    <p className="text-sm text-slate-300 font-medium tracking-wide">{message}</p>
  </div>
);
