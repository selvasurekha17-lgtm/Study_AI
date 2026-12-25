import React, { useEffect, useRef, useState } from "react";
import "./SplitFlapText.css";

export interface SplitFlapTextProps {
  text: string;
  size?: "sm" | "md" | "lg";
  flipSpeed?: number;
  flipsPerChar?: number;
  triggerKey?: string | number;
  accent?: "blue" | "purple" | "emerald" | "amber";
  className?: string;
  reducedMotion?: boolean;
}

const FLAP_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!%./-+:";

const ACCENT_BORDER: Record<string, string> = {
  blue: "rgba(56, 189, 248, 0.45)",
  purple: "rgba(168, 85, 247, 0.5)",
  emerald: "rgba(16, 185, 129, 0.5)",
  amber: "rgba(251, 191, 36, 0.5)",
};

export const SplitFlapText: React.FC<SplitFlapTextProps> = ({
  text,
  size = "md",
  flipSpeed = 42,
  flipsPerChar = 5,
  triggerKey,
  accent = "blue",
  className = "",
  reducedMotion = false,
}) => {
  const target = (text || "").toUpperCase();
  const systemReduced =
    typeof window !== "undefined" &&
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const disableAnim = reducedMotion || systemReduced;

  const [chars, setChars] = useState<string[]>(() => target.split(""));
  const [flipping, setFlipping] = useState<Set<number>>(() => new Set());
  const lastSignatureRef = useRef<string>("");

  useEffect(() => {
    const signature = `${target}::${triggerKey ?? ""}`;
    if (lastSignatureRef.current === signature) {
      return;
    }
    lastSignatureRef.current = signature;

    if (disableAnim) {
      setChars(target.split(""));
      setFlipping(new Set());
      return;
    }

    const total = target.length;
    const steps = target.split("").map((ch, idx) => {
      if (ch === " ") return 0;
      return flipsPerChar + Math.min(idx, 10);
    });
    const currentSteps = new Array(total).fill(0);

    setChars(
      target.split("").map((ch) => (ch === " " ? " " : FLAP_CHARS[Math.floor(Math.random() * FLAP_CHARS.length)]))
    );

    const timer = window.setInterval(() => {
      let anyPending = false;
      const nextFlipping = new Set<number>();

      setChars((prev) =>
        target.split("").map((targetCh, i) => {
          if (targetCh === " ") return " ";
          if (currentSteps[i] < steps[i]) {
            anyPending = true;
            currentSteps[i] += 1;
            nextFlipping.add(i);
            if (currentSteps[i] >= steps[i]) {
              return targetCh;
            }
            return FLAP_CHARS[(prev[i]?.charCodeAt(0) + i * 3 + currentSteps[i] * 7) % FLAP_CHARS.length];
          }
          return targetCh;
        })
      );
      setFlipping(nextFlipping);

      if (!anyPending) {
        window.clearInterval(timer);
        setFlipping(new Set());
      }
    }, Math.max(20, flipSpeed));

    return () => window.clearInterval(timer);
  }, [target, triggerKey, flipSpeed, flipsPerChar, disableAnim]);

  return (
    <div
      className={`split-flap-container ${className}`}
      role="text"
      aria-label={target}
    >
      {chars.map((ch, idx) => {
        if (ch === " ") {
          return <span key={idx} className={`split-flap-space-${size}`} aria-hidden="true" />;
        }
        return (
          <span
            key={idx}
            aria-hidden="true"
            style={{ borderColor: ACCENT_BORDER[accent] || ACCENT_BORDER.blue }}
            className={`split-flap-tile split-flap-${size} ${
              flipping.has(idx) ? "split-flap-tile--flipping" : ""
            }`}
          >
            {ch}
          </span>
        );
      })}
    </div>
  );
};

export default SplitFlapText;
