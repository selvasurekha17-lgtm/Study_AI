import React, { useEffect, useState } from "react";
import { MessageSquarePlus, Save, ShieldCheck, Star, UserCircle } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { SplitFlapText } from "../components/animations/SplitFlapText";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../api/endpoints";

const FEEDBACK_CATEGORIES = [
  { id: "animations_design", label: "Animations & Design" },
  { id: "ui", label: "User Interface" },
  { id: "chatbot", label: "Chatbot" },
  { id: "test_generation", label: "Test Generation" },
  { id: "games", label: "Games" },
  { id: "syllabus_content", label: "Syllabus & Content" },
  { id: "performance", label: "Performance" },
  { id: "other", label: "Other" },
];

const formatCategoryLabel = (cat: string) =>
  FEEDBACK_CATEGORIES.find((c) => c.id === cat)?.label || cat.replace(/_/g, " ");

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const toast = useToast();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [targetYear, setTargetYear] = useState(user?.profile?.target_year || 2027);
  const [targetPct, setTargetPct] = useState(user?.profile?.target_percentage || 90);
  const [dailyMins, setDailyMins] = useState(user?.profile?.daily_study_minutes || 120);
  const [bio, setBio] = useState(user?.profile?.bio || "");
  const [hideEmail, setHideEmail] = useState(user?.profile?.privacy_hide_email ?? true);
  const [reducedMotion, setReducedMotion] = useState(user?.profile?.reduced_motion ?? false);
  const [saving, setSaving] = useState(false);

  // Student review state
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewCat, setReviewCat] = useState("animations_design");
  const [reviewComment, setReviewComment] = useState("");
  const [submittingReview, setSubmittingReview] = useState(false);
  const [myReviews, setMyReviews] = useState<any[]>([]);

  useEffect(() => {
    api.myReviews().then(setMyReviews).catch(() => {});
  }, []);

  const handleReviewSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewComment.trim()) return;
    setSubmittingReview(true);
    try {
      await api.submitReview({
        rating: reviewRating,
        category: reviewCat,
        comment: reviewComment.trim(),
      });
      setReviewComment("");
      const updated = await api.myReviews();
      setMyReviews(updated);
      toast.push("Thank you! Your review has been sent to the Admin team.", "success");
    } catch (err: any) {
      toast.push(err.message || "Could not submit review.", "error");
    } finally {
      setSubmittingReview(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateProfile({
        full_name: fullName,
        target_year: Number(targetYear),
        target_percentage: Number(targetPct),
        daily_study_minutes: Number(dailyMins),
        bio,
        privacy_hide_email: hideEmail,
        reduced_motion: reducedMotion,
      });
      await refreshUser();
      toast.push("Profile & study preferences updated.", "success");
    } catch (err: any) {
      toast.push(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell title="Student Profile & Privacy">
      <div className="max-w-2xl mx-auto glass-card p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-4 pb-5 border-b border-white/10">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center shadow-glow">
            <UserCircle className="w-9 h-9 text-white" />
          </div>
          <div>
            <h2 className="font-display text-2xl font-bold text-white">{user?.full_name}</h2>
            <p className="text-sm text-slate-400">
              {user?.email} · CBSE Class 12 ({user?.role})
            </p>
          </div>
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="input-futuristic" />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Board Target Year</label>
              <input
                type="number"
                value={targetYear}
                onChange={(e) => setTargetYear(Number(e.target.value))}
                className="input-futuristic"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Target Score (%)</label>
              <input
                type="number"
                min={40}
                max={100}
                value={targetPct}
                onChange={(e) => setTargetPct(Number(e.target.value))}
                className="input-futuristic"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Daily Study (min)</label>
              <input
                type="number"
                min={15}
                max={600}
                value={dailyMins}
                onChange={(e) => setDailyMins(Number(e.target.value))}
                className="input-futuristic"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Study Goals Bio</label>
            <textarea rows={3} value={bio} onChange={(e) => setBio(e.target.value)} className="input-futuristic" />
          </div>

          <div className="rounded-2xl bg-white/5 border border-white/10 p-4 space-y-3 text-xs text-slate-300">
            <p className="font-semibold text-white flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400" /> Privacy &amp; Accessibility
            </p>
            <label className="flex items-center gap-2.5 cursor-pointer">
              <input type="checkbox" checked={hideEmail} onChange={(e) => setHideEmail(e.target.checked)} className="accent-electric-500" />
              Keep my email hidden from any shared student views
            </label>
            <label className="flex items-center gap-2.5 cursor-pointer">
              <input type="checkbox" checked={reducedMotion} onChange={(e) => setReducedMotion(e.target.checked)} className="accent-electric-500" />
              Prefer reduced 3D animations for better accessibility / battery life
            </label>
          </div>

          <button type="submit" disabled={saving} className="btn-primary py-2.5 px-6">
            <Save className="w-4 h-4" />
            {saving ? "Saving..." : "Save Changes"}
          </button>
        </form>

        {/* Share Platform Review (persisted for Admin Reviews tab) */}
        <div className="pt-6 border-t border-white/10 space-y-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-xs text-electric-400 font-semibold">
              <MessageSquarePlus className="w-4 h-4" /> Student Feedback Portal
            </div>
            <SplitFlapText
              text="SHARE FEEDBACK & REVIEWS"
              size="sm"
              accent="purple"
              triggerKey="feedback-heading"
              reducedMotion={Boolean(user?.profile?.reduced_motion)}
            />
          </div>
          <form onSubmit={handleReviewSubmit} className="space-y-3">
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-1">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    type="button"
                    onClick={() => setReviewRating(star)}
                    className="p-1"
                    aria-label={`Rate ${star} stars`}
                  >
                    <Star
                      className={`w-5 h-5 ${
                        star <= reviewRating ? "fill-amber-400 text-amber-400" : "text-slate-600"
                      }`}
                    />
                  </button>
                ))}
              </div>
              <select
                value={reviewCat}
                onChange={(e) => setReviewCat(e.target.value)}
                className="input-futuristic w-auto text-xs py-1.5"
              >
                {FEEDBACK_CATEGORIES.map((c) => (
                  <option key={c.id} value={c.id} className="bg-navy-950">
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
            <textarea
              rows={2}
              required
              minLength={3}
              value={reviewComment}
              onChange={(e) => setReviewComment(e.target.value)}
              placeholder="Tell us what you love or what we should improve..."
              className="input-futuristic text-xs"
            />
            <button type="submit" disabled={submittingReview} className="btn-secondary text-xs py-2 px-4">
              {submittingReview ? "Submitting..." : "Submit Review"}
            </button>
          </form>

          {myReviews.length > 0 && (
            <div className="space-y-2 pt-2">
              {myReviews.map((r) => (
                <div key={r.id} className="rounded-xl bg-white/5 border border-white/10 p-3 text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="text-amber-300 font-semibold">
                      {"★".repeat(r.rating)} · {formatCategoryLabel(r.category)}
                    </span>
                    <span className="text-slate-500">{r.created_at?.slice(0, 10)}</span>
                  </div>
                  <p className="text-slate-200">{r.comment}</p>
                  {r.admin_reply && (
                    <p className="text-cyan-300 pt-1 border-t border-white/10">
                      <strong>Admin Reply:</strong> {r.admin_reply}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
};
