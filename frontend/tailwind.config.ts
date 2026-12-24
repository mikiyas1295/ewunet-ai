import type { Config } from "tailwindcss";
export default {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: { colors: {
    bg: "rgb(var(--bg) / <alpha-value>)", surface: "rgb(var(--surface) / <alpha-value>)",
    line: "rgb(var(--line) / <alpha-value>)", ink: "rgb(var(--ink) / <alpha-value>)",
    mute: "rgb(var(--mute) / <alpha-value>)", brand: "rgb(var(--brand) / <alpha-value>)",
    ok: "rgb(var(--ok) / <alpha-value>)", warn: "rgb(var(--warn) / <alpha-value>)", bad: "rgb(var(--bad) / <alpha-value>)",
  }, fontFamily: { sans: ["Inter", "Noto Sans Ethiopic", "system-ui", "sans-serif"] } } },
  plugins: [],
} satisfies Config;
