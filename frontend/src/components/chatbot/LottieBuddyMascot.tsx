import React, { useState } from "react";
import { Lottie } from "lottie-react";
import bundledRobotData from "../../assets/lottie/lottie-buddy.json";

/**
 * Automatically bundles a user-supplied static robot image if present in `src/assets/`
 * (e.g., `lottie-buddy-mascot.webp` / `.png` / `.jpg`) without causing any HTTP 404
 * errors in dev or production builds when no image file has been added yet.
 */
const STATIC_MASCOT_GLOB = import.meta.glob(
  "../../assets/lottie-buddy-mascot.{webp,png,jpg,jpeg}",
  { eager: true, import: "default" }
) as Record<string, string>;

export const BUNDLED_MASCOT_IMAGE_URL: string | null =
  Object.values(STATIC_MASCOT_GLOB)[0] ?? null;

export interface LottieBuddyMascotProps {
  size: number;
  lottieData?: any;
  speed?: number;
  reducedMotion?: boolean;
  alt?: string;
  className?: string;
}

/**
 * Renders the official Lottie Buddy mascot image (if supplied in `src/assets/`)
 * or the validated, crash-free bundled `lottie-buddy.json` animation via `lottie-react`.
 * Never triggers a 404 network error and never renders an emoji/placeholder box.
 */
export const LottieBuddyMascot: React.FC<LottieBuddyMascotProps> = ({
  size,
  lottieData,
  speed = 1,
  reducedMotion = false,
  alt = "Lottie Buddy Robot Mascot",
  className = "",
}) => {
  const [imgFailed, setImgFailed] = useState(false);

  if (BUNDLED_MASCOT_IMAGE_URL && !imgFailed) {
    return (
      <img
        src={BUNDLED_MASCOT_IMAGE_URL}
        alt={alt}
        width={size}
        height={size}
        onError={() => setImgFailed(true)}
        style={{ width: size, height: size }}
        className={`object-cover object-top select-none pointer-events-none shrink-0 rounded-full ${className}`}
      />
    );
  }

  return (
    <div
      style={{ width: size, height: size }}
      className={`flex items-center justify-center shrink-0 aspect-square pointer-events-none ${className}`}
      aria-label={alt}
    >
      <Lottie
        src={lottieData || bundledRobotData}
        loop={!reducedMotion}
        autoplay={!reducedMotion}
        speed={reducedMotion ? 0.3 : speed}
        style={{ width: size, height: size, display: "block" }}
      />
    </div>
  );
};

export default LottieBuddyMascot;
