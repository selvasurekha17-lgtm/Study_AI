import React, { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import "./DecryptedText.css";

export interface DecryptedTextProps {
  text: string;
  effect?: "scramble" | "cipher";
  animateOn?: "view" | "hover" | "both" | "always";
  sequential?: boolean;
  revealDirection?: "start" | "end" | "center";
  speed?: number;
  maxIterations?: number;
  loop?: boolean;
  characters?: string;
  className?: string;
  encryptedClassName?: string;
  parentClassName?: string;
  reducedMotion?: boolean;
}

const DEFAULT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%&*?";

export const DecryptedText: React.FC<DecryptedTextProps> = ({
  text,
  effect = "scramble",
  animateOn = "view",
  sequential = true,
  revealDirection = "start",
  speed = 40,
  maxIterations = 8,
  loop = false,
  characters = DEFAULT_CHARS,
  className = "",
  encryptedClassName = "",
  parentClassName = "",
  reducedMotion = false,
}) => {
  const [displayText, setDisplayText] = useState<string>(text);
  const [isScrambling, setIsScrambling] = useState<boolean>(false);
  const [revealedIndices, setRevealedIndices] = useState<Set<number>>(() => new Set());
  const [inView, setInView] = useState<boolean>(animateOn === "always");
  const [hoverTrigger, setHoverTrigger] = useState<number>(0);
  const containerRef = useRef<HTMLSpanElement | null>(null);

  const systemReduced =
    typeof window !== "undefined" &&
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const disableAnim = reducedMotion || systemReduced;

  useEffect(() => {
    if (animateOn === "always" || animateOn === "hover") {
      setInView(true);
      return;
    }
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setInView(true);
          observer.disconnect();
        }
      },
      { threshold: 0.1 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [animateOn]);

  useEffect(() => {
    if (disableAnim) {
      setDisplayText(text);
      setRevealedIndices(new Set(Array.from({ length: text.length }, (_, i) => i)));
      setIsScrambling(false);
      return;
    }
    if (!inView && animateOn !== "hover") return;

    const getNextIndex = (revealed: Set<number>): number => {
      const len = text.length;
      if (revealDirection === "end") return len - 1 - revealed.size;
      if (revealDirection === "center") {
        const mid = Math.floor(len / 2);
        const offset = Math.floor(revealed.size / 2);
        const candidate = revealed.size % 2 === 0 ? mid + offset : mid - offset - 1;
        if (candidate >= 0 && candidate < len && !revealed.has(candidate)) {
          return candidate;
        }
      }
      for (let i = 0; i < len; i++) {
        if (!revealed.has(i)) return i;
      }
      return 0;
    };

    const scrambleChar = (ch: string, idx: number) => {
      if (ch === " ") return " ";
      if (effect === "cipher") {
        return characters[(idx * 7 + ch.charCodeAt(0)) % characters.length];
      }
      return characters[Math.floor(Math.random() * characters.length)];
    };

    let revealed = new Set<number>();
    let iteration = 0;
    setIsScrambling(true);
    setRevealedIndices(new Set());

    const timer = window.setInterval(() => {
      if (sequential) {
        if (revealed.size < text.length) {
          const idx = getNextIndex(revealed);
          revealed = new Set(revealed);
          revealed.add(idx);
          setRevealedIndices(revealed);
          setDisplayText(
            text
              .split("")
              .map((ch, i) => (ch === " " || revealed.has(i) ? ch : scrambleChar(ch, i)))
              .join("")
          );
        } else if (loop) {
          revealed = new Set();
          setRevealedIndices(new Set());
        } else {
          window.clearInterval(timer);
          setIsScrambling(false);
          setDisplayText(text);
        }
      } else {
        iteration += 1;
        setDisplayText(
          text
            .split("")
            .map((ch, i) => (ch === " " ? " " : scrambleChar(ch, i)))
            .join("")
        );
        if (iteration >= maxIterations) {
          if (loop) {
            iteration = 0;
          } else {
            window.clearInterval(timer);
            setIsScrambling(false);
            setRevealedIndices(new Set(Array.from({ length: text.length }, (_, i) => i)));
            setDisplayText(text);
          }
        }
      }
    }, Math.max(16, speed));

    return () => window.clearInterval(timer);
  }, [text, effect, animateOn, sequential, revealDirection, speed, maxIterations, loop, characters, inView, hoverTrigger, disableAnim]);

  const handleHover = () => {
    if (animateOn === "hover" || animateOn === "both") {
      setHoverTrigger((t) => t + 1);
    }
  };

  return (
    <motion.span
      ref={containerRef}
      initial={{ opacity: 0.9 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.2 }}
      onMouseEnter={handleHover}
      className={`decrypted-text-wrapper ${parentClassName}`}
      aria-label={text}
    >
      {displayText.split("").map((ch, idx) => {
        const revealed = disableAnim || !isScrambling || revealedIndices.has(idx) || ch === " ";
        return (
          <span
            key={idx}
            aria-hidden="true"
            className={
              revealed
                ? `decrypted-char-revealed ${className}`
                : `decrypted-char-encrypted ${encryptedClassName}`
            }
          >
            {ch}
          </span>
        );
      })}
    </motion.span>
  );
};

export default DecryptedText;
