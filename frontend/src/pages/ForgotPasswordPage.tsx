import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { KeyRound, Sparkles } from "lucide-react";
import { api } from "../api/endpoints";
import { useToast } from "../context/ToastContext";

export const ForgotPasswordPage: React.FC = () => {
  const toast = useToast();
  const navigate = useNavigate();
  const [step, setStep] = useState<"request" | "reset">("request");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [info, setInfo] = useState("");
  const [error, setError] = useState("");

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const res = await api.forgotPassword(email);
      setInfo(res.message);
      if (res.dev_reset_token) {
        setToken(res.dev_reset_token);
        toast.push("Development reset token pre-filled for local testing.", "info");
      }
      setStep("reset");
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const res = await api.resetPassword({
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      toast.push(res.message, "success");
      navigate("/login");
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md glass-panel rounded-3xl p-8 border border-white/15">
        <Link to="/" className="inline-flex items-center gap-2 mb-6">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <span className="font-display font-bold text-white text-lg">AI ExamPrep</span>
        </Link>

        <div className="flex items-center gap-2 mb-2">
          <KeyRound className="w-5 h-5 text-electric-400" />
          <h1 className="font-display text-2xl font-bold text-white">Reset Password</h1>
        </div>
        <p className="text-sm text-slate-400 mb-6">
          {step === "request"
            ? "Enter your registered email to generate a secure password reset token."
            : "Enter the reset token and your new password."}
        </p>

        {info && (
          <div className="mb-4 rounded-xl bg-electric-500/15 border border-electric-400/30 px-4 py-2.5 text-xs text-blue-200">
            {info}
          </div>
        )}
        {error && (
          <div className="mb-4 rounded-xl bg-orange-500/15 border border-orange-500/35 px-4 py-2.5 text-sm text-orange-200">
            {error}
          </div>
        )}

        {step === "request" ? (
          <form onSubmit={handleRequest} className="space-y-4">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-futuristic"
              placeholder="student@example.com"
            />
            <button type="submit" className="btn-primary w-full py-3">Send Reset Token</button>
          </form>
        ) : (
          <form onSubmit={handleReset} className="space-y-4">
            <input
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="input-futuristic font-mono text-xs"
              placeholder="Paste reset token"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="input-futuristic"
              placeholder="New password (8+ chars)"
            />
            <input
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="input-futuristic"
              placeholder="Confirm new password"
            />
            <button type="submit" className="btn-primary w-full py-3">Update Password</button>
          </form>
        )}

        <p className="text-center text-sm text-slate-400 mt-6">
          <Link to="/login" className="text-electric-400 hover:text-white">Back to Login</Link>
        </p>
      </div>
    </div>
  );
};
