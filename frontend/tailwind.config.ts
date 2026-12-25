import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          canvas: "#F5F6F8",
          surface: "#FFFFFF",
          elevated: "#F8F9FB",
          hover: "#F1F3F6",
        },
        border: {
          subtle: "#E2E5EB",
          strong: "#CBD2DC",
        },
        accent: {
          DEFAULT: "#EA580C",
          hover: "#C2410C",
          muted: "rgba(234, 88, 12, 0.09)",
        },
        text: {
          primary: "#111827",
          secondary: "#4B5563",
          muted: "#6B7280",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
