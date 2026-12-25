import React from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, Sparkles } from "lucide-react";

export const Footer: React.FC = () => (
  <footer className="border-t border-white/10 bg-navy-950/90 mt-20">
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 grid grid-cols-1 md:grid-cols-4 gap-8">
      <div className="md:col-span-2">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="font-display font-bold text-white text-lg">AI ExamPrep</span>
        </div>
        <p className="text-sm text-slate-400 max-w-md leading-relaxed">
          Dedicated AI-powered board examination preparation platform exclusively built for CBSE Class 12 students.
          Powered by strict marking-scheme rubrics, handwritten OCR preprocessing, and adaptive analytics.
        </p>
        <div className="mt-4 inline-flex items-center gap-2 text-xs text-emerald-400/90 bg-emerald-500/10 border border-emerald-500/20 px-3 py-1.5 rounded-full">
          <ShieldCheck className="w-3.5 h-3.5" />
          Privacy-first protection for student accounts &amp; answer sheets
        </div>
      </div>

      <div>
        <h4 className="font-semibold text-white text-sm mb-3">Platform</h4>
        <ul className="space-y-2 text-sm text-slate-400">
          <li><a href="#features" className="hover:text-white transition">Features</a></li>
          <li><a href="#subjects" className="hover:text-white transition">Class 12 Subjects</a></li>
          <li><a href="#how-it-works" className="hover:text-white transition">How It Works</a></li>
          <li><Link to="/register" className="hover:text-white transition">Create Student Account</Link></li>
        </ul>
      </div>

      <div>
        <h4 className="font-semibold text-white text-sm mb-3">Legal &amp; Support</h4>
        <ul className="space-y-2 text-sm text-slate-400">
          <li><a href="#about" className="hover:text-white transition">About</a></li>
          <li><a href="mailto:support@aiexamprep.edu" className="hover:text-white transition">Contact</a></li>
          <li><a href="#privacy" className="hover:text-white transition">Privacy Policy</a></li>
          <li><a href="#terms" className="hover:text-white transition">Terms of Service</a></li>
        </ul>
      </div>
    </div>
    <div className="border-t border-white/5 py-5 text-center text-xs text-slate-500">
      © {new Date().getFullYear()} AI ExamPrep — CBSE Class 12 Board Preparation Platform. Demo bank items are clearly labeled [DEMO].
    </div>
  </footer>
);
