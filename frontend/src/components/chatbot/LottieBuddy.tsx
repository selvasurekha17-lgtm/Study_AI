import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  History,
  Loader2,
  Plus,
  Sparkles,
  ThumbsUp,
  Trash2,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import bundledRobotData from "../../assets/lottie/lottie-buddy.json";
import { DecryptedText } from "../animations/DecryptedText";
import { SlingButton } from "../animations/SlingButton";
import { LottieBuddyMascot } from "./LottieBuddyMascot";
import { api } from "../../api/endpoints";
import { API_BASE_URL } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

type BotState =
  | "idle"
  | "greeting"
  | "listening"
  | "thinking"
  | "answering"
  | "error"
  | "celebration";

interface ChatMsg {
  id: number | string;
  role: "user" | "assistant";
  content: string;
  subject_name?: string | null;
  status?: "ok" | "error";
  created_at?: string | null;
}

interface ConversationSummary {
  id: number;
  title: string;
  subject_name?: string | null;
  message_count: number;
  updated_at?: string | null;
}

const SUBJECTS = [
  "Physics",
  "Chemistry",
  "Mathematics",
  "Biology",
  "Computer Science",
  "English",
];

const STATUS_LABEL: Record<BotState, string> = {
  idle: "",
  greeting: "READY TO HELP YOU!",
  listening: "RECEIVING YOUR MESSAGE...",
  thinking: "ANALYSING YOUR DOUBT...",
  answering: "HERE IS YOUR ANSWER!",
  error: "SORRY! SOMETHING WENT WRONG.",
  celebration: "GLAD THAT HELPED!",
};

const STATE_RING: Record<BotState, string> = {
  idle: "ring-electric-400/40",
  greeting: "ring-cyan-400/70",
  listening: "ring-blue-400/80",
  thinking: "ring-neon-purple/90 animate-pulse",
  answering: "ring-emerald-400/80",
  error: "ring-orange-500/85",
  celebration: "ring-amber-400/90",
};

const STATE_SPEED: Record<BotState, number> = {
  idle: 0.9,
  greeting: 1.35,
  listening: 1.25,
  thinking: 2.0,
  answering: 1.15,
  error: 0.45,
  celebration: 1.8,
};

const renderFormatted = (text: string) => {
  const parts = text.split(/(```[\s\S]*?```)/g);
  return parts.map((part, i) => {
    if (part.startsWith("```") && part.endsWith("```")) {
      const code = part.replace(/^```[a-zA-Z]*\n?/, "").replace(/```$/, "");
      return (
        <pre
          key={i}
          className="my-2 p-2.5 rounded-lg bg-black/50 border border-white/10 text-[11px] font-mono text-cyan-200 overflow-x-auto whitespace-pre-wrap"
        >
          {code}
        </pre>
      );
    }
    return (
      <span key={i} className="whitespace-pre-wrap break-words">
        {part.split(/(\*\*[^*]+\*\*)/g).map((seg, j) => {
          if (seg.startsWith("**") && seg.endsWith("**")) {
            return (
              <strong key={j} className="font-semibold text-white">
                {seg.slice(2, -2)}
              </strong>
            );
          }
          return seg;
        })}
      </span>
    );
  });
};

export const LottieBuddy: React.FC = () => {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [botState, setBotState] = useState<BotState>("idle");
  const [lottieData, setLottieData] = useState<any>(bundledRobotData);

  const [subject, setSubject] = useState<string>("");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [errorText, setErrorText] = useState<string | null>(null);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [loadingConv, setLoadingConv] = useState(false);

  const endRef = useRef<HTMLDivElement | null>(null);
  const reducedMotion = Boolean(user?.profile?.reduced_motion);

  // Derive authenticated student's first name dynamically (never hardcoded, never ID/email!)
  const studentDisplayName = useMemo(() => {
    const raw = (user?.full_name || "").trim();
    if (!raw) return "Student";
    const first = raw.split(/\s+/)[0];
    return first.replace(/[^a-zA-Z'-]/g, "") || raw;
  }, [user?.full_name]);

  const greetingText = useMemo(
    () => `Welcome, ${studentDisplayName}! I'm Lottie Buddy. How can I help you today?`,
    [studentDisplayName]
  );

  // Load active custom Lottie JSON from backend if uploaded by admin; fallback to bundled asset
  useEffect(() => {
    let active = true;
    fetch(`${API_BASE_URL}/chatbot/asset`)
      .then((res) => (res.ok ? res.json() : null))
      .then((json) => {
        if (active && json && typeof json === "object" && Array.isArray(json.layers)) {
          setLottieData(json);
        }
      })
      .catch(() => {
        // Keep bundled asset silently
      });
    return () => {
      active = false;
    };
  }, []);

  // Load conversation list when panel opens
  useEffect(() => {
    if (!open || !user) return;
    setBotState((prev) => (prev === "idle" ? "greeting" : prev));
    api
      .chatbotConversations()
      .then((list) => setConversations(Array.isArray(list) ? list : []))
      .catch(() => {});
  }, [open, user]);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, open, sending]);

  if (!user) return null;

  const refreshConversations = async () => {
    try {
      const list = await api.chatbotConversations();
      setConversations(Array.isArray(list) ? list : []);
    } catch {
      // ignore
    }
  };

  const handleNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setErrorText(null);
    setBotState("greeting");
    setShowHistory(false);
  };

  const handleOpenConversation = async (convId: number) => {
    setLoadingConv(true);
    setErrorText(null);
    try {
      const conv = await api.chatbotGetConversation(convId);
      setActiveConvId(conv.id);
      setSubject(conv.subject_name || "");
      setMessages(Array.isArray(conv.messages) ? conv.messages : []);
      setBotState("idle");
      setShowHistory(false);
    } catch (err: any) {
      setErrorText(err.message || "Could not load conversation history.");
      setBotState("error");
    } finally {
      setLoadingConv(false);
    }
  };

  const handleDeleteConversation = async (convId: number, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.chatbotDeleteConversation(convId);
      if (activeConvId === convId) handleNewChat();
      await refreshConversations();
    } catch {
      // ignore
    }
  };

  const handleSend = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;

    setErrorText(null);
    setInput("");
    setSending(true);
    setBotState("listening");

    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: tempId, role: "user", content: trimmed, subject_name: subject || null, status: "ok" },
    ]);

    // Transition immediately to thinking once message dispatch begins
    queueMicrotask(() => setBotState("thinking"));

    try {
      const res = await api.chatbotSendMessage({
        message: trimmed,
        conversation_id: activeConvId,
        subject_name: subject || null,
      });
      setActiveConvId(res.conversation_id);
      setMessages((prev) => {
        const withoutTemp = prev.filter((m) => m.id !== tempId);
        return [...withoutTemp, res.user_message, res.assistant_message];
      });
      setBotState("answering");
      await refreshConversations();
    } catch (err: any) {
      const msg =
        (typeof err?.message === "string" && err.message) ||
        "Unable to reach Lottie Buddy right now. Please try again.";
      setErrorText(msg);
      setBotState("error");
    } finally {
      setSending(false);
    }
  };

  const statusText = STATUS_LABEL[botState];

  return (
    <>
      {/* Floating Chatbot Launcher Button (Cute Robot Lottie — never a plain blue square!) */}
      <motion.button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label={open ? "Close Lottie Buddy chatbot" : "Open Lottie Buddy chatbot"}
        data-testid="lottie-buddy-fab"
        animate={reducedMotion ? undefined : { y: [0, -5, 0] }}
        transition={reducedMotion ? undefined : { repeat: Infinity, duration: 3.2, ease: "easeInOut" }}
        className={`fixed bottom-5 right-5 z-40 w-[68px] h-[68px] rounded-full bg-navy-950/90 backdrop-blur-md border border-electric-400/50 shadow-glow ring-2 ${STATE_RING[botState]} hover:scale-105 active:scale-95 transition-transform flex items-center justify-center overflow-visible`}
      >
        <div className="w-[58px] h-[58px] flex items-center justify-center pointer-events-none">
          <LottieBuddyMascot
            size={58}
            lottieData={lottieData}
            speed={reducedMotion ? 0.3 : 1}
            reducedMotion={reducedMotion}
          />
        </div>
        {!open && (
          <span className="absolute top-0 right-0 w-3.5 h-3.5 rounded-full bg-emerald-400 border-2 border-navy-950" />
        )}
      </motion.button>

      {/* Opened Chat Panel */}
      <AnimatePresence>
        {open && (
          <motion.section
            initial={{ opacity: 0, y: 20, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.96 }}
            transition={{ duration: 0.2 }}
            data-testid="lottie-buddy-panel"
            className="fixed bottom-24 right-4 sm:right-5 z-50 w-[calc(100vw-2rem)] sm:w-[410px] max-w-[430px] h-[min(610px,calc(100vh-8rem))] flex flex-col rounded-3xl bg-navy-950/95 backdrop-blur-2xl border border-electric-400/30 shadow-2xl overflow-hidden"
          >
            {/* Header */}
            <header className="px-4 py-3 border-b border-white/10 bg-gradient-to-r from-electric-600/20 via-navy-900/90 to-neon-purple/20 flex items-center justify-between gap-2 shrink-0">
              <div className="flex items-center gap-2.5 min-w-0">
                <div
                  className={`w-12 h-12 rounded-2xl bg-navy-950/90 border border-electric-400/40 ring-2 ${STATE_RING[botState]} flex items-center justify-center overflow-hidden shrink-0`}
                >
                  <LottieBuddyMascot
                    size={44}
                    lottieData={lottieData}
                    speed={reducedMotion ? 0.3 : STATE_SPEED[botState] ?? 1}
                    reducedMotion={reducedMotion}
                  />
                </div>
                <div className="min-w-0">
                  <h2 className="font-display font-bold text-white text-base leading-tight truncate">
                    I&apos;m Lottie Buddy!
                  </h2>
                  <p className="text-[11px] text-cyan-300/90 truncate">
                    Your AI Study Companion
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  onClick={() => setShowHistory((h) => !h)}
                  title="Chat history"
                  className={`p-1.5 rounded-lg text-xs transition ${
                    showHistory
                      ? "bg-electric-500/25 text-white"
                      : "text-slate-400 hover:text-white hover:bg-white/10"
                  }`}
                >
                  <History className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={handleNewChat}
                  title="New conversation"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
                >
                  <Plus className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close chat"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </header>

            {/* Subject Selector Pills */}
            <div className="px-3 py-2 border-b border-white/10 flex gap-1.5 overflow-x-auto no-scrollbar shrink-0 bg-navy-900/50">
              <button
                type="button"
                onClick={() => setSubject("")}
                className={`px-2.5 py-1 rounded-full text-[11px] font-medium whitespace-nowrap border transition ${
                  subject === ""
                    ? "bg-electric-500/25 border-electric-400 text-white"
                    : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                }`}
              >
                All Subjects
              </button>
              {SUBJECTS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSubject(s)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium whitespace-nowrap border transition ${
                    subject === s
                      ? "bg-purple-500/25 border-neon-purple text-white"
                      : "bg-white/5 border-white/10 text-slate-400 hover:text-white"
                  }`}
                >
                  {s === "Computer Science" ? "CS" : s === "Mathematics" ? "Maths" : s}
                </button>
              ))}
            </div>

            {/* DecryptedText Live Status Strip */}
            {statusText && (
              <div
                data-testid="chatbot-status"
                className={`px-3.5 py-1.5 text-[11px] font-mono font-semibold tracking-wider border-b border-white/10 flex items-center gap-2 shrink-0 ${
                  botState === "error"
                    ? "bg-orange-500/15 text-orange-300"
                    : botState === "answering"
                    ? "bg-emerald-500/10 text-emerald-300"
                    : botState === "thinking" || botState === "listening"
                    ? "bg-electric-500/15 text-cyan-300"
                    : botState === "celebration"
                    ? "bg-amber-500/10 text-amber-300"
                    : "bg-white/5 text-slate-300"
                }`}
              >
                {sending ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                ) : botState === "error" ? (
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                ) : (
                  <Sparkles className="w-3.5 h-3.5 shrink-0" />
                )}
                <DecryptedText
                  key={`${botState}-${messages.length}`}
                  text={statusText}
                  effect="scramble"
                  animateOn="view"
                  sequential={true}
                  revealDirection="start"
                  speed={40}
                  maxIterations={8}
                  loop={false}
                  reducedMotion={reducedMotion}
                />
              </div>
            )}

            {/* Main Body: History Drawer OR Chat Messages */}
            {showHistory ? (
              <div className="flex-1 overflow-y-auto p-3 space-y-2">
                <div className="flex items-center justify-between px-1 mb-1">
                  <span className="text-xs font-semibold text-slate-300">Your Conversations</span>
                  <button
                    type="button"
                    onClick={handleNewChat}
                    className="text-[11px] text-electric-400 hover:underline inline-flex items-center gap-1"
                  >
                    <Plus className="w-3 h-3" /> New Chat
                  </button>
                </div>
                {conversations.length === 0 ? (
                  <p className="text-xs text-slate-500 px-2 py-8 text-center">
                    No previous chats yet. Ask Lottie Buddy your first Class 12 doubt!
                  </p>
                ) : (
                  conversations.map((c) => (
                    <div
                      key={c.id}
                      onClick={() => handleOpenConversation(c.id)}
                      className={`p-3 rounded-xl border cursor-pointer flex items-center justify-between gap-2 transition ${
                        activeConvId === c.id
                          ? "bg-electric-500/20 border-electric-400/50"
                          : "bg-white/5 border-white/10 hover:bg-white/10"
                      }`}
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-white truncate">{c.title}</p>
                        <p className="text-[10px] text-slate-400">
                          {c.subject_name || "All Subjects"} · {c.message_count} messages
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => handleDeleteConversation(c.id, e)}
                        title="Delete conversation"
                        className="p-1 text-slate-500 hover:text-orange-400 shrink-0"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            ) : (
              <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
                {/* Single Automatic Greeting Banner (Never duplicated on re-render, never asks for name) */}
                <div className="rounded-2xl bg-gradient-to-br from-electric-500/15 to-neon-purple/15 border border-electric-400/25 p-3.5 text-xs text-slate-100 leading-relaxed flex items-center gap-3">
                  <div className="w-12 h-12 rounded-full border border-cyan-400/40 bg-navy-950/90 overflow-hidden shrink-0 aspect-square flex items-center justify-center">
                    <LottieBuddyMascot
                      size={42}
                      lottieData={lottieData}
                      speed={reducedMotion ? 0.3 : 1}
                      reducedMotion={reducedMotion}
                    />
                  </div>
                  <span>{greetingText}</span>
                </div>

                {loadingConv && (
                  <div className="flex items-center justify-center py-6 text-xs text-slate-400 gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" /> Loading conversation...
                  </div>
                )}

                {messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                        m.role === "user"
                          ? "bg-gradient-to-r from-electric-600 to-neon-purple text-white"
                          : m.status === "error"
                          ? "bg-orange-500/15 border border-orange-400/35 text-orange-200"
                          : "bg-white/[0.07] border border-white/10 text-slate-100"
                      }`}
                    >
                      {m.subject_name && m.role === "user" && (
                        <span className="block text-[9px] uppercase tracking-wider text-white/75 mb-1">
                          {m.subject_name}
                        </span>
                      )}
                      {renderFormatted(m.content)}
                      {m.role === "assistant" && m.status !== "error" && (
                        <div className="mt-2 pt-1.5 border-t border-white/10 flex justify-end">
                          <button
                            type="button"
                            onClick={() => setBotState("celebration")}
                            title="Helpful answer!"
                            className="inline-flex items-center gap-1 text-[10px] text-slate-400 hover:text-amber-300 transition"
                          >
                            <ThumbsUp className="w-3 h-3" /> Helpful
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {sending && (
                  <div className="flex justify-start">
                    <div className="rounded-2xl bg-white/[0.07] border border-white/10 px-3.5 py-2.5 text-xs text-cyan-200 flex items-center gap-2">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Thinking with Gemini...</span>
                    </div>
                  </div>
                )}

                {errorText && (
                  <div
                    role="alert"
                    className="rounded-xl bg-orange-500/15 border border-orange-400/40 px-3.5 py-2.5 text-xs text-orange-200 flex items-start gap-2"
                  >
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-orange-300" />
                    <span>{errorText}</span>
                  </div>
                )}

                <div ref={endRef} />
              </div>
            )}

            {/* Input Form with Elastic SlingButton (NO name field anywhere!) */}
            <form
              onSubmit={handleSend}
              className="p-3 border-t border-white/10 bg-navy-900/80 flex items-center gap-2 shrink-0"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={`Ask any ${subject || "Class 12"} doubt...`}
                disabled={sending}
                className="flex-1 rounded-xl bg-navy-950 border border-white/15 px-3.5 py-2.5 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-electric-400 focus:ring-2 focus:ring-electric-500/20 disabled:opacity-60"
              />
              <SlingButton
                onFire={() => handleSend()}
                disabled={!input.trim()}
                loading={sending}
                ariaLabel="Send message to Lottie Buddy"
                reducedMotion={reducedMotion}
              />
            </form>
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
};

export default LottieBuddy;
