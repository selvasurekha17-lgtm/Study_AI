import React, { useEffect, useMemo, useState } from "react";
import { motion } from "motion/react";
import { Sparkles } from "lucide-react";
import "./AgentRelay.css";

export interface SubjectAgentItem {
  id: string;
  name: string;
  task: string;
  color: string;
}

export const SUBJECT_AGENTS: SubjectAgentItem[] = [
  { id: "physics", name: "Physics", task: "Explore Physics", color: "#46bfa6" },
  { id: "chemistry", name: "Chemistry", task: "Explore Chemistry", color: "#a689ff" },
  { id: "mathematics", name: "Mathematics", task: "Explore Mathematics", color: "#fc995c" },
  { id: "biology", name: "Biology", task: "Explore Biology", color: "#46bfa6" },
  { id: "computer-science", name: "Computer Science", task: "Explore Programming", color: "#60a5fa" },
  { id: "english", name: "English", task: "Explore English", color: "#f472b6" },
];

export interface AgentRelayProps {
  selectedId: string;
  onSelect: (agentId: string) => void;
  reducedMotion?: boolean;
}

// Radial coordinates around center (50, 50) inside a 100x100 SVG viewBox
const NODE_POSITIONS = [
  { x: 18, y: 22, angle: -140 },
  { x: 50, y: 12, angle: -90 },
  { x: 82, y: 22, angle: -40 },
  { x: 82, y: 78, angle: 40 },
  { x: 50, y: 88, angle: 90 },
  { x: 18, y: 78, angle: 140 },
];

export const AgentRelay: React.FC<AgentRelayProps> = ({
  selectedId,
  onSelect,
  reducedMotion = false,
}) => {
  const activeIndex = useMemo(() => {
    const idx = SUBJECT_AGENTS.findIndex((a) => a.id === selectedId);
    return idx >= 0 ? idx : 0;
  }, [selectedId]);

  const activeAgent = SUBJECT_AGENTS[activeIndex];
  const activePos = NODE_POSITIONS[activeIndex];

  const [pulseKey, setPulseKey] = useState(0);
  const [arrivedId, setArrivedId] = useState<string>(activeAgent.id);

  useEffect(() => {
    setPulseKey((k) => k + 1);
    if (reducedMotion) {
      setArrivedId(activeAgent.id);
      return;
    }
    const timer = window.setTimeout(() => {
      setArrivedId(activeAgent.id);
    }, 360);
    return () => window.clearTimeout(timer);
  }, [activeAgent.id, reducedMotion]);

  return (
    <div
      className="agent-relay-shell p-4 sm:p-6"
      data-testid="agent-relay"
      data-selected-agent={activeAgent.id}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <p className="text-[11px] uppercase tracking-widest text-cyan-300 font-semibold">
            Subject Signal Relay
          </p>
          <p className="text-xs text-slate-400">
            Select a Class 12 subject to direct the signal hub and highlight its card below.
          </p>
        </div>
        <span
          className="text-xs font-semibold px-3 py-1 rounded-full border"
          style={{
            borderColor: `${activeAgent.color}66`,
            backgroundColor: `${activeAgent.color}1F`,
            color: activeAgent.color,
          }}
        >
          {activeAgent.task}
        </span>
      </div>

      {/* Interactive Relay Canvas (Desktop + Mobile responsive) */}
      <div className="relative w-full h-[290px] sm:h-[310px] max-w-3xl mx-auto">
        <svg
          className="absolute inset-0 w-full h-full pointer-events-none"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {SUBJECT_AGENTS.map((agent, idx) => {
            const pos = NODE_POSITIONS[idx];
            const isActive = agent.id === activeAgent.id;
            return (
              <line
                key={agent.id}
                x1="50"
                y1="50"
                x2={pos.x}
                y2={pos.y}
                stroke={isActive ? agent.color : "rgba(148, 163, 184, 0.2)"}
                strokeWidth={isActive ? "1.1" : "0.45"}
                strokeDasharray={isActive ? "none" : "2 2"}
                opacity={isActive ? 0.95 : 0.65}
              />
            );
          })}

          {/* Animated Signal Pulse Orb traveling from Hub -> Selected Subject */}
          {!reducedMotion && (
            <motion.circle
              key={`pulse-${pulseKey}-${activeAgent.id}`}
              r="2.1"
              fill={activeAgent.color}
              initial={{ cx: 50, cy: 50, opacity: 1 }}
              animate={{ cx: activePos.x, cy: activePos.y, opacity: [1, 1, 0.2] }}
              transition={{ duration: 0.45, ease: "easeOut" }}
              className="agent-relay-pulse-dot"
              style={{ color: activeAgent.color }}
            />
          )}
        </svg>

        {/* Central Rotating Hub */}
        <div
          className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-10 w-20 h-20 sm:w-24 sm:h-24 rounded-full bg-navy-950/95 border border-white/20 shadow-glow flex flex-col items-center justify-center text-center"
        >
          <div
            className="agent-relay-hub-ring"
            style={{
              borderColor: `${activeAgent.color}88`,
              transform: `rotate(${activePos.angle}deg)`,
            }}
          />
          <Sparkles className="w-5 h-5 mb-0.5" style={{ color: activeAgent.color }} />
          <span className="text-[10px] font-bold text-white leading-tight">CBSE 12</span>
          <span className="text-[9px] text-slate-400">HUB</span>
        </div>

        {/* 6 Subject Relay Nodes */}
        {SUBJECT_AGENTS.map((agent, idx) => {
          const pos = NODE_POSITIONS[idx];
          const isActive = agent.id === activeAgent.id;
          const showArrival = arrivedId === agent.id;
          return (
            <button
              key={agent.id}
              type="button"
              onClick={() => onSelect(agent.id)}
              data-testid={`relay-node-${agent.id}`}
              style={{
                left: `${pos.x}%`,
                top: `${pos.y}%`,
                transform: "translate(-50%, -50%)",
                borderColor: isActive ? agent.color : "rgba(255,255,255,0.14)",
                backgroundColor: isActive ? `${agent.color}26` : "rgba(13, 18, 48, 0.9)",
                boxShadow: isActive ? `0 0 22px ${agent.color}55` : "none",
                color: agent.color,
              }}
              className="agent-relay-node absolute z-20 px-2.5 sm:px-3.5 py-2 rounded-2xl border backdrop-blur-lg text-center min-w-[92px] sm:min-w-[126px]"
            >
              {isActive && showArrival && !reducedMotion && (
                <span key={`arr-${pulseKey}`} className="agent-relay-arrival-ring" />
              )}
              <span
                className="block text-[11px] sm:text-xs font-bold whitespace-nowrap"
                style={{ color: isActive ? "#ffffff" : "#e2e8f0" }}
              >
                {agent.name}
              </span>
              <span className="hidden sm:block text-[10px] text-slate-300/90 mt-0.5">
                {agent.task}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
};

export default AgentRelay;
