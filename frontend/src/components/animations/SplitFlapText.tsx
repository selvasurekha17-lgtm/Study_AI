import React, { useEffect, useState } from "react";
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

const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
const DIGITS = "0123456789";

const ACCENT_BORDER: Record<string, string> = {
  blue: "rgba(56, 189, 248, 0.45)",
  purple: "rgba(168, 85, 247, 0.5)",
  emerald: "rgba(16, 185, 129, 0.5)",
  amber: "rgba(251, 191, 36, 0.5)",
};

function randomMatchingChar(targetCh: string): string {
  if (/[A-Z]/.test(targetCh)) {
    return LETTERS[Math.floor(Math.random() * LETTERS.length)];
  }
  if (/[0-9]/.test(targetCh)) {
    return DIGITS[Math.floor(Math.random() * DIGITS.length)];
  }
  // Keep punctuation, commas, slashes, percent signs, and exclamation marks crisp
  return targetCh;
}

export const SplitFlapText: React.FC<SplitFlapTextProps> = ({
  text,
  size = "md",
  flipSpeed = 38,
  flipsPerChar = 4,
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

  useEffect(() => {
    if (!target) {
      setChars([]);
      setFlipping(new Set());
      return;
    }

    if (disableAnim) {
      setChars(target.split(""));
      setFlipping(new Set());
      return;
    }

    // StrictMode-safe: always runs cleanly from start on mount/remount and ALWAYS settles on `target`
    let cancelled = false;
    const targetArr = target.split("");
    const totalSteps = targetArr.map((ch, idx) => {
      if (ch === " " || !/[A-Z0-9]/.test(ch)) return 0;
      return Math.max(2, flipsPerChar) + Math.min(idx, 6);
    });
    const progress = new Array(targetArr.length).fill(0);

    // Initialize with type-matched characters (never show stray symbols over letters)
    setChars(targetArr.map((ch) => (ch === " " ? " " : randomMatchingChar(ch))));

    const maxTicks = Math.max(0, ...totalSteps) + 2;
    let tick = 0;

    const timer = window.setInterval(() => {
      if (cancelled) {
        window.clearInterval(timer);
        return;
      }
      tick += 1;
      let anyPending = false;
      const nextFlipping = new Set<number>();

      const nextChars = targetArr.map((targetCh, i) => {
        if (targetCh === " " || totalSteps[i] === 0) return targetCh;
        if (progress[i] < totalSteps[i] && tick < maxTicks) {
          anyPending = true;
          progress[i] += 1;
          if (progress[i] >= totalSteps[i]) {
            return targetCh;
          }
          nextFlipping.add(i);
          return randomMatchingChar(targetCh);
        }
        return targetCh;
      });

      setChars(nextChars);
      setFlipping(nextFlipping);

      if (!anyPending || tick >= maxTicks) {
        window.clearInterval(timer);
        if (!cancelled) {
          setChars(targetArr);
          setFlipping(new Set());
        }
      }
    }, Math.max(20, flipSpeed));

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [target, triggerKey, flipSpeed, flipsPerChar, disableAnim]);

  return (
    <div
      className={`split-flap-container ${className}`}
      role="text"
      aria-label={target}
      data-final-text={target}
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
