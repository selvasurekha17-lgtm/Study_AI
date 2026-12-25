import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, Lock, Mail, ShieldCheck, Sparkles, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [consent, setConsent] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (!consent) {
      setError("Please acknowledge the student privacy notice to continue.");
      return;
    }
    setSubmitting(true);
    try {
      const user = await register({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
        is_minor_consent_acknowledged: consent,
      });
      toast.push(`Welcome to AI ExamPrep, ${user.full_name}!`, "success");
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-12">
      <motion.div
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-md glass-panel rounded-3xl p-8 border border-white/15"
      >
        <Link to="/" className="inline-flex items-center gap-2 mb-6">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="font-display font-bold text-white text-lg">AI ExamPrep</span>
        </Link>

        <h1 className="font-display text-2xl font-bold text-white mb-1">Create Student Account</h1>
        <p className="text-sm text-slate-400 mb-6">Start preparing for CBSE Class 12 board exams with AI feedback.</p>

        {error && (
          <div className="mb-4 rounded-xl bg-orange-500/15 border border-orange-500/35 px-4 py-2.5 text-sm text-orange-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-futuristic pl-10"
                placeholder="Your full name"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-futuristic pl-10"
                placeholder="student@example.com"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Password (8+ chars, letters &amp; numbers)</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-futuristic pl-10"
                placeholder="Create a strong password"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Confirm Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="password"
                required
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="input-futuristic pl-10"
                placeholder="Re-enter password"
              />
            </div>
          </div>

          <label className="flex items-start gap-2.5 text-xs text-slate-400 bg-white/5 rounded-xl p-3 border border-white/10 cursor-pointer">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5 accent-electric-500"
            />
            <span className="leading-relaxed">
              <ShieldCheck className="w-3.5 h-3.5 inline text-emerald-400 mr-1" />
              I understand student records and uploaded handwritten sheets are stored privately and never shared publicly. If under 18, I have parental/guardian awareness.
            </span>
          </label>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
            {submitting ? "Creating account..." : "Create Account"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>

        <p className="text-center text-sm text-slate-400 mt-6">
          Already registered?{" "}
          <Link to="/login" className="text-electric-400 hover:text-white font-medium">
            Sign in
          </Link>
        </p>
      </motion.div>
    </div>
  );
};
