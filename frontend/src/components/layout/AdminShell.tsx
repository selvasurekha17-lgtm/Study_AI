import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpenCheck,
  Bot,
  ClipboardList,
  Database,
  FileCheck2,
  FileText,
  Gamepad2,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  ScrollText,
  Server,
  Shield,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { cn } from "../../utils/cn";
import { NotificationBell } from "../ui/NotificationBell";

export interface AdminNavItem {
  id: string;
  label: string;
  icon: React.FC<{ className?: string }>;
}

export const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  { id: "overview", label: "Admin Overview", icon: LayoutDashboard },
  { id: "students", label: "Student Management", icon: Users },
  { id: "activity", label: "Student Activity", icon: Activity },
  { id: "performance", label: "Academic Analytics", icon: BarChart3 },
  { id: "pdf", label: "Test & Paper Mgmt", icon: FileText },
  { id: "approvals", label: "Paper Approvals", icon: FileCheck2 },
  { id: "questions", label: "Question Bank", icon: Database },
  { id: "flagged", label: "Flagged Evaluations", icon: ClipboardList },
  { id: "syllabus", label: "CBSE Syllabus", icon: BookOpenCheck },
  { id: "reviews", label: "Feedback Management", icon: MessageSquare },
  { id: "chatbot", label: "Chatbot Analytics", icon: Bot },
  { id: "lottie", label: "Lottie Buddy Assets", icon: Sparkles },
  { id: "games", label: "Game Analytics", icon: Gamepad2 },
  { id: "system", label: "System & Versions", icon: Server },
  { id: "audit", label: "Audit Logs", icon: ScrollText },
];

export const AdminShell: React.FC<{
  children: React.ReactNode;
  activeTab: string;
  onSelectTab: (tabId: string) => void;
  title?: string;
}> = ({ children, activeTab, onSelectTab, title }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex flex-col h-full">
      <div className="h-16 px-5 flex items-center justify-between border-b border-amber-400/20">
        <Link to="/admin" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center shadow-lg">
            <Shield className="w-4 h-4 text-white" />
          </div>
          <div>
            <span className="font-display font-bold text-white text-base tracking-tight">
              Admin <span className="text-amber-300">Console</span>
            </span>
            <p className="text-[10px] text-amber-300/80 uppercase tracking-widest -mt-0.5">
              AI ExamPrep Control
            </p>
          </div>
        </Link>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden p-1.5 text-slate-400 hover:text-white"
          aria-label="Close admin sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Administrator Navigation">
        {ADMIN_NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectTab(item.id);
                setSidebarOpen(false);
              }}
              className={cn(
                "w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all text-left",
                isActive
                  ? "bg-gradient-to-r from-amber-500/25 to-orange-500/15 text-amber-100 border border-amber-400/40"
                  : "text-slate-400 hover:text-white hover:bg-white/5 border border-transparent"
              )}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t border-white/10 space-y-2">
        <div className="px-3 py-2 rounded-xl bg-amber-500/10 border border-amber-400/20 flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
            {(user?.full_name || "A").charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
            <p className="text-[11px] text-amber-300 truncate">Administrator</p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-3.5 py-2 rounded-xl text-sm font-medium text-slate-400 hover:text-orange-300 hover:bg-orange-500/10 transition"
        >
          <LogOut className="w-4 h-4" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex">
      {/* Desktop Admin Sidebar (zero student examination items!) */}
      <aside className="hidden lg:flex w-64 shrink-0 flex-col fixed inset-y-0 left-0 z-30 bg-navy-950/92 backdrop-blur-xl border-r border-amber-400/15">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/65 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="relative w-72 max-w-[82vw] bg-navy-950 border-r border-amber-400/20 flex flex-col h-full">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Admin Workspace */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 px-4 sm:px-6 flex items-center justify-between border-b border-amber-400/15 bg-navy-950/80 backdrop-blur-xl">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:text-white hover:bg-white/5"
              aria-label="Open admin menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="font-display font-semibold text-white text-lg truncate">
              {title || "Administrator Dashboard"}
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <NotificationBell onSelectNotification={() => onSelectTab("approvals")} />
            <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-amber-500/10 border border-amber-400/30 text-xs text-amber-200 font-semibold">
              <Shield className="w-3.5 h-3.5" />
              Platform Administration
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
};

export default AdminShell;
