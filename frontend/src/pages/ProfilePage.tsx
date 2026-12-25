import React, { useState } from "react";
import { Save, ShieldCheck, UserCircle } from "lucide-react";
import { AppShell } from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../api/endpoints";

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
      </div>
    </AppShell>
  );
};
