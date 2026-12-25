/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#050714",
          900: "#080c21",
          850: "#0d1230",
          800: "#12183f",
          700: "#1c2459",
        },
        electric: {
          400: "#60a5fa",
          500: "#3b82f6",
          600: "#2563eb",
        },
        neon: {
          purple: "#a855f7",
          violet: "#7c3aed",
          cyan: "#22d3ee",
        },
      },
      fontFamily: {
        sans: ["'Inter'", "system-ui", "sans-serif"],
        display: ["'Space Grotesk'", "'Inter'", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 0 28px rgba(59, 130, 246, 0.25)",
        "glow-purple": "0 0 32px rgba(168, 85, 247, 0.28)",
        glass: "0 8px 32px rgba(0, 0, 0, 0.4)",
      },
    },
  },
  plugins: [],
};
