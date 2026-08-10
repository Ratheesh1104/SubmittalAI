import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    path.join(here, "index.html"),
    path.join(here, "src/**/*.{js,jsx}"),
  ],
  theme: {
    extend: {
      colors: {
        void: "#030304",
        matter: "#0F1115",
        stardust: "#94A3B8",
        boundary: "#1E293B",
        bitcoin: "#F7931A",
        burnt: "#EA580C",
        gold: "#FFD600",
      },
      fontFamily: {
        heading: ['"Space Grotesk"', "sans-serif"],
        body: ['"Inter"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      boxShadow: {
        "glow-orange": "0 0 20px -5px rgba(234,88,12,0.5)",
        "glow-orange-lg": "0 0 30px -5px rgba(247,147,26,0.6)",
        "glow-gold": "0 0 20px rgba(255,214,0,0.3)",
        "glow-card": "0 0 30px -10px rgba(247,147,26,0.2)",
        elevate: "0 0 50px -10px rgba(247,147,26,0.1)",
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-16px)" },
        },
      },
      animation: {
        float: "float 8s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
