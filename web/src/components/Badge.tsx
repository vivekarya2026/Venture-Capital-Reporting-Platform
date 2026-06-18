import type { ReactNode } from "react";

type Tone = "neutral" | "success" | "warn" | "error" | "info" | "accent";

const tones: Record<Tone, string> = {
  neutral: "border-border bg-surface-2 text-text-secondary",
  success: "border-accent/40 bg-accent/10 text-success-text",
  warn: "border-warn/40 bg-warn/10 text-warn",
  error: "border-error/40 bg-error/10 text-error",
  info: "border-border bg-surface-2 text-text-secondary",
  accent: "border-accent/50 bg-accent/15 text-success-text",
};

const icons: Record<Tone, string> = {
  neutral: "•",
  success: "✓",
  warn: "▲",
  error: "✕",
  info: "ℹ",
  accent: "✦",
};

interface BadgeProps {
  tone?: Tone;
  children: ReactNode;
  icon?: ReactNode | false;
  className?: string;
}

// Badge always pairs color with an icon + text — never color alone.
export function Badge({ tone = "neutral", children, icon, className = "" }: BadgeProps) {
  const glyph = icon === false ? null : (icon ?? icons[tone]);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-pill border px-2.5 py-1 text-xs font-semibold ${tones[tone]} ${className}`}
    >
      {glyph != null && <span aria-hidden="true">{glyph}</span>}
      <span>{children}</span>
    </span>
  );
}
