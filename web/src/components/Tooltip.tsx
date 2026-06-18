import { useId, useState, type ReactNode } from "react";

interface TooltipProps {
  label: string;
  children: ReactNode;
}

// Accessible tooltip — used for IRR / MOIC definitions.
export function Tooltip({ label, children }: TooltipProps) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-flex">
      <span
        tabIndex={0}
        aria-describedby={open ? id : undefined}
        className="cursor-help border-b border-dotted border-text-secondary outline-none"
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
      >
        {children}
      </span>
      {open && (
        <span
          role="tooltip"
          id={id}
          className="absolute bottom-full left-1/2 z-30 mb-2 w-56 -translate-x-1/2 rounded-card border border-border bg-surface-2 px-3 py-2 text-xs font-normal normal-case tracking-normal text-text-secondary shadow-lg"
        >
          {label}
        </span>
      )}
    </span>
  );
}

export const METRIC_DEFINITIONS: Record<string, string> = {
  IRR: "Internal Rate of Return — the annualized return that sets the net present value of all cash flows to zero.",
  MOIC: "Multiple on Invested Capital — total value (current value + distributions) divided by capital invested.",
  DPI: "Distributions to Paid-In — cash returned to investors divided by capital paid in.",
};
