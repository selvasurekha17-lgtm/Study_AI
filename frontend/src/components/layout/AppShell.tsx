import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  ClipboardList,
  Compass,
  Gamepad2,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  Sparkles,
  UserCircle,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { cn } from "../../utils/cn";
import { LottieBuddy } from "../chatbot/LottieBuddy";

export const AppShell: React.FC<{ children: React.ReactNode; title?: string }> = ({
  children,
  title,
}) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/practice-tests", label: "Practice Tests", icon: ClipboardList },
    { to: "/subjects", label: "Subjects", icon: BookOpen },
    { to: "/performance", label: "My Performance", icon: BarChart3 },
    { to: "/recommendations", label: "Study Recommendations", icon: Compass },
    { to: "/games", label: "Formula Games", icon: Gamepad2 },
    { to: "/history", label: "Test History", icon: History },
    { to: "/profile", label: "Profile", icon: UserCircle },
  ];

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="h-16 px-5 flex items-center justify-between border-b border-white/10">
        <Link to={user?.role === "admin" ? "/admin" : "/dashboard"} className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center shadow-glow">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <span className="font-display font-bold text-white text-base tracking-tight">
              AI <span className="text-gradient">ExamPrep</span>
            </span>
            <p className="text-[10px] text-slate-400 uppercase tracking-widest -mt-0.5">
              CBSE Class 12
            </p>
          </div>
        </Link>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden p-1.5 text-slate-400 hover:text-white"
          aria-label="Close sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all",
                  isActive
                    ? "bg-gradient-to-r from-electric-600/30 to-neon-purple/25 text-white border border-electric-400/35 shadow-glow"
                    : "text-slate-400 hover:text-white hover:bg-white/5 border border-transparent"
                )
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}

        {user?.role === "admin" && (
          <NavLink
            to="/admin"
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all mt-3",
                isActive
                  ? "bg-amber-500/20 text-amber-200 border border-amber-400/40"
                  : "text-amber-300/80 hover:text-amber-200 hover:bg-amber-500/10 border border-amber-500/20"
              )
            }
          >
            <Shield className="w-4 h-4 shrink-0" />
            <span>Admin Console</span>
          </NavLink>
        )}
      </nav>

      <div className="p-3 border-t border-white/10 space-y-2">
        <div className="px-3 py-2 rounded-xl bg-white/5 flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-electric-500 to-neon-purple flex items-center justify-center text-xs font-bold text-white shrink-0">
            {(user?.full_name || "S").charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
            <p className="text-[11px] text-slate-400 capitalize">{user?.role} · Class 12</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-3.5 py-2 rounded-xl text-sm font-medium text-slate-400 hover:text-orange-300 hover:bg-orange-500/10 transition"
        >
          <LogOut className="w-4 h-4" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex w-64 shrink-0 flex-col fixed inset-y-0 left-0 z-30 bg-navy-950/85 backdrop-blur-xl border-r border-white/10">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/65 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative w-72 max-w-[82vw] bg-navy-950 border-r border-white/10 flex flex-col h-full">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 px-4 sm:px-6 flex items-center justify-between border-b border-white/10 bg-navy-950/70 backdrop-blur-xl">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:text-white hover:bg-white/5"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="font-display font-semibold text-white text-lg truncate">
              {title || "Student Dashboard"}
            </h1>
          </div>
          <div className="flex items-center gap-3">
            {user?.profile && (
              <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/5 border border-white/10 text-xs">
                <span className="text-amber-400 font-semibold">{user.profile.total_xp} XP</span>
                <span className="text-slate-500">|</span>
                <span className="text-emerald-400 font-semibold">
                  {user.profile.current_streak_days}d streak
                </span>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
      <LottieBuddy />
    </div>
  );
};
