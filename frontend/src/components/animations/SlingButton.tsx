import React, { useRef, useState } from "react";
import { Loader2, Send } from "lucide-react";
import { motion } from "motion/react";
import "./SlingButton.css";

export interface SlingButtonProps {
  onFire: () => void;
  disabled?: boolean;
  loading?: boolean;
  label?: string;
  ariaLabel?: string;
  reducedMotion?: boolean;
  className?: string;
}

const MAX_PULL = 40;
const FIRE_THRESHOLD = 16;

export const SlingButton: React.FC<SlingButtonProps> = ({
  onFire,
  disabled = false,
  loading = false,
  label = "",
  ariaLabel = "Send message",
  reducedMotion = false,
  className = "",
}) => {
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [launching, setLaunching] = useState(false);
  const startRef = useRef<{ x: number; y: number } | null>(null);
  const movedRef = useRef(false);

  const blocked = disabled || loading;
  const pullDist = Math.hypot(offset.x, offset.y);
  const armed = dragging && pullDist >= FIRE_THRESHOLD;

  const fireOnce = () => {
    if (blocked) return;
    setLaunching(true);
    window.setTimeout(() => setLaunching(false), 260);
    onFire();
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (blocked || reducedMotion) return;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    startRef.current = { x: e.clientX, y: e.clientY };
    movedRef.current = false;
    setDragging(true);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!dragging || !startRef.current) return;
    const dx = e.clientX - startRef.current.x;
    const dy = e.clientY - startRef.current.y;
    const dist = Math.hypot(dx, dy);
    if (dist > 4) movedRef.current = true;
    const clamped = Math.min(MAX_PULL, dist);
    const angle = Math.atan2(dy, dx);
    setOffset({
      x: Math.cos(angle) * clamped,
      y: Math.sin(angle) * clamped,
    });
  };

  const handlePointerUp = () => {
    if (!dragging) return;
    const shouldFire = pullDist >= FIRE_THRESHOLD || !movedRef.current;
    setDragging(false);
    startRef.current = null;
    setOffset({ x: 0, y: 0 });
    if (shouldFire) {
      fireOnce();
    }
  };

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    // Keyboard / screen reader click or reduced-motion click
    if (reducedMotion || e.detail === 0) {
      fireOnce();
    }
  };

  return (
    <div className={`sling-btn-wrapper ${className}`}>
      {/* Elastic Sling Band */}
      {dragging && pullDist > 2 && (
        <svg className="sling-btn-band" width="100%" height="100%" viewBox="-50 -50 100 100">
          <line
            x1="0"
            y1="0"
            x2={offset.x}
            y2={offset.y}
            stroke={armed ? "#34d399" : "#38bdf8"}
            strokeWidth="3"
            strokeLinecap="round"
            strokeDasharray={armed ? "none" : "4 3"}
          />
          <circle
            cx="0"
            cy="0"
            r="4"
            fill={armed ? "#34d399" : "#a855f7"}
            opacity="0.85"
          />
        </svg>
      )}

      {armed && <span className="sling-btn-hint">Release to send!</span>}

      <motion.button
        type="button"
        aria-label={ariaLabel}
        data-testid="sling-send-btn"
        disabled={blocked}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
        onClick={handleClick}
        animate={
          reducedMotion
            ? { x: 0, y: 0, scale: 1 }
            : launching
            ? { x: 8, y: -6, scale: 0.92 }
            : { x: offset.x, y: offset.y, scale: dragging ? 1.06 : 1 }
        }
        transition={
          dragging
            ? { type: "tween", duration: 0.04 }
            : { type: "spring", stiffness: 520, damping: 20 }
        }
        className={`sling-btn-core ${armed ? "sling-btn-core--armed" : ""}`}
        title="Click or drag & release to send"
      >
        {loading ? (
          <Loader2 className="w-4 h-4 animate-spin" />
        ) : (
          <Send className="w-4 h-4" />
        )}
        {label ? <span>{label}</span> : null}
      </motion.button>
    </div>
  );
};

export default SlingButton;
