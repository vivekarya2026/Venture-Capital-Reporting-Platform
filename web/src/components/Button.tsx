import { forwardRef, type ButtonHTMLAttributes } from "react";
import { Spinner } from "./Spinner";

type Variant = "primary" | "secondary" | "destructive" | "ghost";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
  size?: "md" | "lg";
}

const base =
  "hover-lift inline-flex items-center justify-center gap-2 rounded-control font-mono font-semibold " +
  "transition-colors disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 " +
  "focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent";

const variants: Record<Variant, string> = {
  primary: "bg-accent text-bg hover:bg-accent-hover",
  secondary: "border border-border bg-surface-2 text-text hover:border-accent",
  destructive: "border border-error/50 bg-surface-2 text-error hover:bg-error/10",
  ghost: "bg-transparent text-text-secondary hover:text-text",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", loading = false, size = "md", className = "", children, disabled, ...rest },
  ref,
) {
  const sizing = size === "lg" ? "min-h-[52px] px-6 text-base" : "min-h-[44px] px-4 text-sm";
  return (
    <button
      ref={ref}
      className={`${base} ${variants[variant]} ${sizing} ${className}`}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading && <Spinner size={16} />}
      {children}
    </button>
  );
});
