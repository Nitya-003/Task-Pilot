/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        obsidian: {
          950: "#06060a",
          900: "#0b0b12",
          850: "#101019",
          800: "#161622",
          700: "#1f1f30",
        },
        violetglow: {
          400: "#c084fc",
          500: "#a855f7",
          600: "#8b5cf6",
          700: "#7c3aed",
        },
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-6px)" },
        },
        pulseGlow: {
          "0%, 100%": { opacity: "0.55", transform: "scale(1)" },
          "50%": { opacity: "1", transform: "scale(1.06)" },
        },
        scanLine: {
          "0%": { transform: "translateY(-100%)", opacity: "0" },
          "50%": { opacity: "0.9" },
          "100%": { transform: "translateY(100%)", opacity: "0" },
        },
        dashFlow: {
          to: { strokeDashoffset: "-24" },
        },
        fadeSlideUp: {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        float: "float 3.8s ease-in-out infinite",
        "pulse-glow": "pulseGlow 2.6s ease-in-out infinite",
        "scan-line": "scanLine 2.2s ease-in-out infinite",
        "dash-flow": "dashFlow 1.2s linear infinite",
        "fade-slide-up": "fadeSlideUp 0.28s ease-out forwards",
      },
      boxShadow: {
        "purple-glow": "0 0 30px -8px rgba(168, 85, 247, 0.35)",
        "card-dark": "0 12px 32px -12px rgba(0, 0, 0, 0.7)",
      },
    },
  },
  plugins: [],
};
