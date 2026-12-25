import React, { useRef, useState } from "react";
import { cn } from "../../utils/cn";

interface SubjectCard3DProps {
  children: React.ReactNode;
  accentColor?: string;
  className?: string;
  onClick?: () => void;
}

/** Interactive 3D tilt & depth perspective card with dynamic radial glow. */
export const SubjectCard3D: React.FC<SubjectCard3DProps> = ({
  children,
  accentColor = "#3b82f6",
  className,
  onClick,
}) => {
  const cardRef = useRef<HTMLDivElement>(null);
  const [transform, setTransform] = useState("perspective(900px) rotateX(0deg) rotateY(0deg)");
  const [glowPos, setGlowPos] = useState({ x: 50, y: 50, active: false });

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const px = x / rect.width;
    const py = y / rect.height;
    const rotY = (px - 0.5) * 14;
    const rotX = (0.5 - py) * 12;
    setTransform(`perspective(900px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) scale3d(1.02,1.02,1.02)`);
    setGlowPos({ x: px * 100, y: py * 100, active: true });
  };

  const handleLeave = () => {
    setTransform("perspective(900px) rotateX(0deg) rotateY(0deg) scale3d(1,1,1)");
    setGlowPos((p) => ({ ...p, active: false }));
  };

  return (
    <div
      ref={cardRef}
      onClick={onClick}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={{ transform, transformStyle: "preserve-3d" }}
      className={cn(
        "relative rounded-2xl border border-white/10 bg-navy-850/70 backdrop-blur-xl p-6 transition-transform duration-200 ease-out overflow-hidden shadow-glass",
        onClick && "cursor-pointer",
        className
      )}
    >
      <div
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: glowPos.active ? 0.35 : 0,
          background: `radial-gradient(280px circle at ${glowPos.x}% ${glowPos.y}%, ${accentColor}, transparent 68%)`,
        }}
      />
      <div
        className="pointer-events-none absolute top-0 left-0 right-0 h-[2px]"
        style={{ background: `linear-gradient(90deg, transparent, ${accentColor}, transparent)` }}
      />
      <div className="relative z-10">{children}</div>
    </div>
  );
};
