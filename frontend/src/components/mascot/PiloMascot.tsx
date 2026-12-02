import type { HTMLAttributes } from "react";

export type MascotMood = "idle" | "thinking" | "working" | "verified" | "empty" | "alert";

interface PiloMascotProps extends HTMLAttributes<HTMLDivElement> {
  mood?: MascotMood;
  size?: "xs" | "sm" | "md" | "lg";
  speech?: string;
  animate?: boolean;
}

const SIZE_MAP: Record<NonNullable<PiloMascotProps["size"]>, number> = {
  xs: 44,
  sm: 72,
  md: 112,
  lg: 156,
};

/**
 * Pilo — TaskPilot's original cartoon desktop co-pilot.
 * An astro-owl micro-navigator with radar ear tufts, glowing visor eyes,
 * and a royal-purple pilot scarf that adapts to agent lifecycle states.
 */
export function PiloMascot({
  mood = "idle",
  size = "md",
  speech,
  animate = true,
  className = "",
  ...rest
}: PiloMascotProps) {
  const px = SIZE_MAP[size];

  const accentGlow =
    mood === "verified"
      ? "#34d399"
      : mood === "alert"
        ? "#f43f5e"
        : mood === "thinking" || mood === "working"
          ? "#c084fc"
          : "#a855f7";

  const visorEyeColor =
    mood === "verified"
      ? "#6ee7b7"
      : mood === "alert"
        ? "#fda4af"
        : "#e9d5ff";

  return (
    <div
      className={`inline-flex flex-col items-center gap-2.5 select-none ${className}`}
      {...rest}
    >
      <div
        className={`relative flex items-center justify-center ${
          animate ? "animate-float" : ""
        }`}
        style={{ width: px, height: px }}
        aria-label={`Pilo mascot (${mood})`}
      >
        {/* Ambient radial aura */}
        <div
          className={`absolute inset-1 rounded-full blur-xl opacity-45 transition-colors duration-500 ${
            animate ? "animate-pulse-glow" : ""
          }`}
          style={{
            background: `radial-gradient(circle, ${accentGlow}66 0%, transparent 72%)`,
          }}
        />

        <svg
          viewBox="0 0 160 160"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="relative z-10 h-full w-full drop-shadow-[0_10px_18px_rgba(0,0,0,0.65)]"
        >
          <defs>
            <linearGradient id="pilo-body" x1="30" y1="24" x2="130" y2="146" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#241c3a" />
              <stop offset="55%" stopColor="#141122" />
              <stop offset="100%" stopColor="#0b0914" />
            </linearGradient>
            <linearGradient id="pilo-visor" x1="40" y1="48" x2="120" y2="96" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#090710" />
              <stop offset="100%" stopColor="#17112a" />
            </linearGradient>
            <linearGradient id="pilo-scarf" x1="38" y1="98" x2="132" y2="132" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#9333ea" />
              <stop offset="50%" stopColor="#7c3aed" />
              <stop offset="100%" stopColor="#581c87" />
            </linearGradient>
            <linearGradient id="pilo-wing" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#4c1d95" />
              <stop offset="100%" stopColor="#1e1633" />
            </linearGradient>
          </defs>

          {/* Subtle holographic orbit ring for thinking / working */}
          {(mood === "thinking" || mood === "working") && (
            <ellipse
              cx="80"
              cy="82"
              rx="66"
              ry="20"
              transform="rotate(-14 80 82)"
              stroke="#c084fc"
              strokeWidth="1.5"
              strokeDasharray="6 6"
              strokeOpacity="0.6"
            />
          )}

          {/* Crown antenna */}
          <path d="M80 28V15" stroke="#a855f7" strokeWidth="3.5" strokeLinecap="round" />
          <circle cx="80" cy="13" r="5" fill={accentGlow} />
          <circle cx="80" cy="13" r="2.2" fill="#ffffff" opacity="0.85" />

          {/* Left & Right radar ear tufts */}
          <path
            d="M44 46L30 24C29 22 32 20 35 22L58 36Z"
            fill="url(#pilo-body)"
            stroke="#7e22ce"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <path
            d="M116 46L130 24C131 22 128 20 125 22L102 36Z"
            fill="url(#pilo-body)"
            stroke="#7e22ce"
            strokeWidth="2"
            strokeLinejoin="round"
          />

          {/* Floating left wing */}
          <path
            d={
              mood === "verified"
                ? "M36 96C20 82 14 66 24 60C32 56 42 74 44 92Z"
                : "M38 96C23 94 18 110 27 118C35 124 44 112 45 100Z"
            }
            fill="url(#pilo-wing)"
            stroke="#8b5cf6"
            strokeWidth="1.8"
          />

          {/* Floating right wing */}
          <path
            d={
              mood === "verified"
                ? "M124 96C140 82 146 66 136 60C128 56 118 74 116 92Z"
                : mood === "empty"
                  ? "M122 95C136 88 144 98 138 110C132 120 119 112 117 101Z"
                  : "M122 96C137 94 142 110 133 118C125 124 116 112 115 100Z"
            }
            fill="url(#pilo-wing)"
            stroke="#8b5cf6"
            strokeWidth="1.8"
          />

          {/* Main capsule body */}
          <rect
            x="38"
            y="34"
            width="84"
            height="100"
            rx="40"
            fill="url(#pilo-body)"
            stroke="#6d28d9"
            strokeWidth="2.2"
          />

          {/* Belly crest plate */}
          <path
            d="M54 112C54 104 106 104 106 112V124C106 130 94 134 80 134C66 134 54 130 54 124V112Z"
            fill="#19142b"
            stroke="#4c1d95"
            strokeWidth="1.4"
          />
          {/* Tiny glowing core emblem on chest */}
          <polygon
            points="80,113 86,120 80,127 74,120"
            fill={accentGlow}
            opacity="0.9"
          />

          {/* Flowing purple pilot scarf */}
          <path
            d="M42 96C58 106 102 106 118 96C122 103 119 110 111 112C94 116 66 116 49 112C41 110 38 103 42 96Z"
            fill="url(#pilo-scarf)"
            stroke="#c084fc"
            strokeWidth="1.3"
          />
          {/* Trailing scarf tail */}
          <path
            d="M107 107L131 118C134 119 134 124 130 125L103 114Z"
            fill="#7c3aed"
            stroke="#c084fc"
            strokeWidth="1.2"
            strokeLinejoin="round"
          />

          {/* Visor bezel */}
          <rect
            x="45"
            y="48"
            width="70"
            height="44"
            rx="20"
            fill="url(#pilo-visor)"
            stroke="#a855f7"
            strokeWidth="2"
          />

          {/* Visor reflection */}
          <path
            d="M54 55C62 52 74 52 84 54"
            stroke="#ffffff"
            strokeOpacity="0.22"
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {/* Eyes based on mood */}
          {mood === "verified" && (
            <>
              {/* Happy crescent eyes */}
              <path
                d="M57 71C60 65 68 65 71 71"
                stroke={visorEyeColor}
                strokeWidth="3.8"
                strokeLinecap="round"
              />
              <path
                d="M89 71C92 65 100 65 103 71"
                stroke={visorEyeColor}
                strokeWidth="3.8"
                strokeLinecap="round"
              />
              {/* Tiny happy beak/smile */}
              <path d="M76 77L80 81L84 77" stroke="#c084fc" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
            </>
          )}

          {mood === "thinking" && (
            <>
              {/* Focused asymmetric visor eyes */}
              <circle cx="64" cy="69" r="6.5" fill={visorEyeColor} />
              <circle cx="66" cy="67" r="2" fill="#090710" />
              <rect x="89" y="66.5" width="14" height="5" rx="2.5" fill="#c084fc" />
              {/* Scanning beam */}
              <line x1="52" y1="81" x2="108" y2="81" stroke="#c084fc" strokeWidth="1.6" strokeDasharray="4 4" />
            </>
          )}

          {mood === "working" && (
            <>
              {/* Determined glowing eyes */}
              <path d="M57 65L71 69L57 73Z" fill={visorEyeColor} />
              <path d="M103 65L89 69L103 73Z" fill={visorEyeColor} />
              <path d="M77 77L80 80L83 77" stroke="#a855f7" strokeWidth="2.2" strokeLinecap="round" />
            </>
          )}

          {mood === "alert" && (
            <>
              <path d="M58 64L70 74M70 64L58 74" stroke={visorEyeColor} strokeWidth="3.2" strokeLinecap="round" />
              <path d="M90 64L102 74M102 64L90 74" stroke={visorEyeColor} strokeWidth="3.2" strokeLinecap="round" />
            </>
          )}

          {(mood === "idle" || mood === "empty") && (
            <>
              {/* Friendly big owl-bot eyes */}
              <circle cx="64" cy="69" r="7" fill={visorEyeColor} />
              <circle cx="65.8" cy="67" r="2.3" fill="#ffffff" />
              <circle cx="96" cy="69" r="7" fill={visorEyeColor} />
              <circle cx="97.8" cy="67" r="2.3" fill="#ffffff" />
              {/* Cute micro-beak */}
              <path d="M77 75L80 79L83 75Z" fill="#c084fc" />
            </>
          )}

          {/* Contextual props */}
          {mood === "verified" && (
            <g>
              <path d="M136 40L138.5 46L144.5 48.5L138.5 51L136 57L133.5 51L127.5 48.5L133.5 46Z" fill="#34d399" />
              <path d="M24 38L26 42L30 44L26 46L24 50L22 46L18 44L22 42Z" fill="#c084fc" />
            </g>
          )}

          {mood === "empty" && (
            <g transform="translate(116, 102)">
              <rect x="0" y="4" width="24" height="18" rx="4" fill="#1e1b33" stroke="#a855f7" strokeWidth="1.6" />
              <path d="M0 7C0 5 2 4 4 4H10L12 7H24" stroke="#a855f7" strokeWidth="1.5" />
            </g>
          )}

          {/* Little hover thrusters / feet */}
          <rect x="57" y="133" width="14" height="8" rx="4" fill="#2e1065" stroke="#8b5cf6" strokeWidth="1.4" />
          <rect x="89" y="133" width="14" height="8" rx="4" fill="#2e1065" stroke="#8b5cf6" strokeWidth="1.4" />
        </svg>
      </div>

      {speech && (
        <div className="max-w-xs rounded-xl border border-purple-500/25 bg-[#12101e]/95 px-3.5 py-2 text-center text-xs text-purple-100 shadow-purple-glow">
          {speech}
        </div>
      )}
    </div>
  );
}
