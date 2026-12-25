import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          canvas: "#09090B",
          surface: "#111114",
          elevated: "#17171C",
          hover: "#1E1E25",
        },
        border: {
          subtle: "#22222A",
          strong: "#32323D",
        },
        accent: {
          DEFAULT: "#F97316",
          hover: "#EA580C",
          muted: "rgba(249, 115, 22, 0.14)",
        },
        text: {
          primary: "#F4F4F5",
          secondary: "#A1A1AA",
          muted: "#71717A",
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
