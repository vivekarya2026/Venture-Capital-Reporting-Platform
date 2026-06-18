/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--color-bg)",
        surface: "var(--color-surface)",
        "surface-2": "var(--color-surface-2)",
        border: "var(--color-border)",
        accent: "var(--color-accent)",
        "accent-hover": "var(--color-accent-hover)",
        text: "var(--color-text)",
        "text-secondary": "var(--color-text-secondary)",
        "success-text": "var(--color-success-text)",
        warn: "var(--color-warn)",
        error: "var(--color-error)",
      },
      fontFamily: {
        display: ["Inter", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "monospace"],
      },
      fontSize: {
        "display-lg": ["64px", { lineHeight: "1.04", fontWeight: "500" }],
        "display-md": ["40px", { lineHeight: "1.1", fontWeight: "500" }],
        "display-sm": ["28px", { lineHeight: "1.2", fontWeight: "500" }],
        body: ["16px", { lineHeight: "1.6", fontWeight: "400" }],
        label: ["12px", { lineHeight: "1.2", fontWeight: "600", letterSpacing: "0.08em" }],
      },
      borderRadius: {
        card: "15px",
        control: "15px",
        pill: "9999px",
      },
      spacing: {
        1: "8px",
        2: "16px",
        3: "24px",
        4: "32px",
        5: "40px",
        6: "64px",
        7: "80px",
      },
      maxWidth: {
        content: "1024px",
      },
      transitionTimingFunction: {
        smooth: "var(--ease-smooth)",
      },
      transitionDuration: {
        micro: "120ms",
        small: "240ms",
        medium: "400ms",
      },
      keyframes: {
        reveal: {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "toast-in": {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        spin: {
          "0%": { transform: "rotate(0deg)" },
          "100%": { transform: "rotate(360deg)" },
        },
      },
      animation: {
        reveal: "reveal var(--dur-small) var(--ease-smooth) both",
        "toast-in": "toast-in var(--dur-small) var(--ease-smooth) both",
        spin: "spin 0.8s linear infinite",
      },
    },
  },
  plugins: [],
};
