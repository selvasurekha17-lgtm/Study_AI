import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Atom,
  BarChart3,
  BookOpen,
  BrainCircuit,
  Camera,
  CheckCircle2,
  Code2,
  Dna,
  FlaskConical,
  Gamepad2,
  ShieldCheck,
  Sigma,
  Sparkles,
  Target,
} from "lucide-react";
import { Navbar } from "../components/layout/Navbar";
import { Footer } from "../components/layout/Footer";
import { HeroScene } from "../components/three/HeroScene";
import { SubjectCard3D } from "../components/three/SubjectCard3D";
import { api } from "../api/endpoints";
import type { Subject } from "../types";
import { usePrefersReducedMotion } from "../utils/cn";

const ICON_MAP: Record<string, React.FC<{ className?: string }>> = {
  Atom,
  FlaskConical,
  Sigma,
  Dna,
  Code2,
  BookOpen,
};

const FEATURES = [
  {
    title: "Intelligent Test Generation",
    desc: "Generate fresh full-syllabus, chapter-wise, topic-wise, or PYQ tests tuned by marks and difficulty — with zero silent repetition.",
    icon: BrainCircuit,
    color: "from-electric-500 to-cyan-400",
  },
  {
    title: "AI Answer Evaluation",
    desc: "Strict marking-scheme-based rubric evaluation scoring individual scientific points, accepted equivalents, and penalising misconceptions.",
    icon: CheckCircle2,
    color: "from-emerald-500 to-teal-400",
  },
  {
    title: "Handwritten Answer Recognition",
    desc: "Upload JPG, PNG, or PDF answer sheets enhanced via OpenCV preprocessing and pluggable OCR with manual text verification before grading.",
    icon: Camera,
    color: "from-neon-purple to-pink-500",
  },
  {
    title: "Personalised Learning",
    desc: "Weak-topic detection automatically crafts a weekly 7-day study schedule aligned with your target percentage and daily study hours.",
    icon: Target,
    color: "from-orange-500 to-amber-400",
  },
  {
    title: "Performance Analytics",
    desc: "Compare comparable attempts with line charts, chapter mastery breakdowns, repeated mistakes tracking, and honest trend verdicts.",
    icon: BarChart3,
    color: "from-sky-500 to-indigo-400",
  },
  {
    title: "Formula Challenge Games",
    desc: "5-minute subject sprints — Formula Master, Equation Race, Formula Sprint, Concept Recall & Logic Sprint — with XP and 1-hour server cooldown.",
    icon: Gamepad2,
    color: "from-purple-500 to-electric-500",
  },
];

const STEPS = [
  { num: "01", title: "Pick Your Class 12 Subject", desc: "Choose Physics, Chemistry, Mathematics, Biology, Computer Science, or English." },
  { num: "02", title: "Configure a Smart Test", desc: "Select Fresh or Revision mode, marks pattern, chapter, and timer — always generating your exact requested count." },
  { num: "03", title: "Type or Upload Handwritten Sheets", desc: "Autosaved exams with OpenCV sheet enhancement and editable OCR verification." },
  { num: "04", title: "Get Strict Rubric Feedback & Plan", desc: "Review point-by-point marks, watch trend analytics, and follow your weekly study plan." },
];

export const LandingPage: React.FC = () => {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    api.getPublicSubjects().then(setSubjects).catch(() => {});
  }, []);

  return (
    <div id="home" className="min-h-screen flex flex-col">
      <Navbar />

      {/* HERO SECTION */}
      <section className="relative overflow-hidden pt-10 pb-20 lg:pt-16 lg:pb-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65 }}
            className="lg:col-span-6 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-electric-500/10 border border-electric-400/30 text-xs font-semibold text-electric-400 tracking-wide">
              <Sparkles className="w-3.5 h-3.5" />
              Exclusively for CBSE Class 12 Board Preparation
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold text-white leading-[1.08] tracking-tight">
              Prepare Smarter.{" "}
              <span className="text-gradient">Perform Better.</span>{" "}
              Achieve More.
            </h1>

            <p className="text-base sm:text-lg text-slate-300 max-w-xl leading-relaxed">
              Your AI-powered companion for CBSE Class 12 board examination preparation —
              combining intelligent test generation, strict rubric-based evaluation, handwritten OCR,
              and personalised study analytics.
            </p>

            <div className="flex flex-wrap gap-4 pt-2">
              <Link to="/register" className="btn-primary text-base px-6 py-3">
                Start Preparing
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a href="#features" className="btn-secondary text-base px-6 py-3">
                Explore Features
              </a>
            </div>

            <div className="pt-4 grid grid-cols-3 gap-4 max-w-md border-t border-white/10">
              <div>
                <div className="font-display font-bold text-2xl text-white">6</div>
                <div className="text-xs text-slate-400">Class 12 Subjects</div>
              </div>
              <div>
                <div className="font-display font-bold text-2xl text-electric-400">Strict</div>
                <div className="text-xs text-slate-400">Marking Rubrics</div>
              </div>
              <div>
                <div className="font-display font-bold text-2xl text-neon-purple">OCR</div>
                <div className="text-xs text-slate-400">Handwritten Support</div>
              </div>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.94 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.75, delay: 0.1 }}
            className="lg:col-span-6 h-[360px] lg:h-[480px] relative"
          >
            <div className="absolute inset-0 rounded-full bg-gradient-to-tr from-electric-600/20 via-neon-purple/20 to-cyan-400/10 blur-3xl pointer-events-none" />
            <HeroScene reducedMotion={reducedMotion} />
          </motion.div>
        </div>
      </section>

      {/* FEATURES SECTION */}
      <section id="features" className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div className="text-center max-w-2xl mx-auto mb-14">
          <p className="text-xs font-semibold uppercase tracking-widest text-electric-400 mb-2">
            Built for Serious Board Preparation
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold text-white mb-4">
            Every Tool You Need to Master Class 12
          </h2>
          <p className="text-slate-400 text-sm sm:text-base">
            Designed around verified question banks, transparent marking rubrics, and distraction-free assessments.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((f, idx) => {
            const Icon = f.icon;
            return (
              <motion.div
                key={f.title}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: idx * 0.06 }}
                className="glass-card glass-card-hover p-6 group"
              >
                <div className={`w-11 h-11 rounded-xl bg-gradient-to-br ${f.color} flex items-center justify-center mb-4 shadow-glow`}>
                  <Icon className="w-5 h-5 text-white" />
                </div>
                <h3 className="font-display font-semibold text-white text-lg mb-2">{f.title}</h3>
                <p className="text-sm text-slate-400 leading-relaxed">{f.desc}</p>
              </motion.div>
            );
          })}
        </div>
      </section>

      {/* SUBJECTS SECTION */}
      <section id="subjects" className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between mb-12 gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-neon-purple mb-2">
              CBSE Class 12 Exclusive
            </p>
            <h2 className="font-display text-3xl sm:text-4xl font-bold text-white">
              Six Core Board Subjects
            </h2>
          </div>
          <Link to="/register" className="text-sm font-medium text-electric-400 hover:text-white inline-flex items-center gap-1.5">
            Sign up to start practising <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {subjects.map((s) => {
            const Icon = ICON_MAP[s.icon_name] || BookOpen;
            return (
              <SubjectCard3D key={s.id} accentColor={s.accent_color}>
                <div className="flex items-start justify-between mb-4">
                  <div
                    className="w-12 h-12 rounded-2xl flex items-center justify-center border border-white/15"
                    style={{ backgroundColor: `${s.accent_color}22`, color: s.accent_color }}
                  >
                    <Icon className="w-6 h-6" />
                  </div>
                  <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-slate-300">
                    Code {s.code}
                  </span>
                </div>
                <h3 className="font-display text-xl font-bold text-white mb-1.5">{s.name}</h3>
                <p className="text-sm text-slate-400 line-clamp-2 mb-4">{s.description}</p>
                <div className="flex items-center justify-between text-xs text-slate-300 pt-3 border-t border-white/10">
                  <span>{s.available_questions} verified items</span>
                  <span className="text-electric-400 font-medium">Game: {s.game_name}</span>
                </div>
              </SubjectCard3D>
            );
          })}
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div className="text-center max-w-2xl mx-auto mb-14">
          <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400 mb-2">
            Seamless Workflow
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold text-white">
            How AI ExamPrep Works
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {STEPS.map((st, idx) => (
            <motion.div
              key={st.num}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: idx * 0.08 }}
              className="glass-card p-6 relative"
            >
              <span className="font-display text-3xl font-bold text-gradient">{st.num}</span>
              <h3 className="font-display font-semibold text-white text-lg mt-3 mb-2">{st.title}</h3>
              <p className="text-sm text-slate-400 leading-relaxed">{st.desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ABOUT / PRIVACY CALLOUT */}
      <section id="about" className="py-12 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div id="privacy" className="rounded-3xl border border-electric-400/25 bg-gradient-to-r from-electric-600/15 via-navy-900/75 to-neon-purple/15 backdrop-blur-xl p-8 md:p-12 flex flex-col lg:flex-row items-center justify-between gap-8">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 text-emerald-400 text-xs font-semibold mb-3">
              <ShieldCheck className="w-4 h-4" />
              Minor-Safe Privacy &amp; Academic Integrity
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-bold text-white mb-3">
              Ready to elevate your CBSE Class 12 board score?
            </h2>
            <p className="text-slate-300 text-sm leading-relaxed" id="terms">
              All question papers are preloaded and curated by administrators — students never upload question papers.
              Your answer sheets stay private and authenticated, never exposed publicly.
            </p>
          </div>
          <Link to="/register" className="btn-primary text-base px-7 py-3.5 shrink-0">
            Create Free Account
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      <Footer />
    </div>
  );
};
