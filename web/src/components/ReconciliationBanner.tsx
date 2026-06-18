interface ReconciliationBannerProps {
  allClear: boolean;
  nFlags: number;
  checked?: number;
  skipped?: string[];
}

// Serial-position: this is the first thing the operator sees on Review.
export function ReconciliationBanner({
  allClear,
  nFlags,
  checked,
  skipped = [],
}: ReconciliationBannerProps) {
  return (
    <div
      role="status"
      className={`rounded-card border p-4 ${
        allClear
          ? "border-accent/40 bg-accent/10 text-success-text"
          : "border-warn/40 bg-warn/10 text-text"
      }`}
    >
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className={`text-2xl ${allClear ? "text-success-text" : "text-warn"}`}
        >
          {allClear ? "✓" : "▲"}
        </span>
        <div>
          <p className="font-display text-lg">
            {allClear ? "All checks passed" : `${nFlags} reconciliation flag${nFlags === 1 ? "" : "s"}`}
          </p>
          <p className="text-sm text-text-secondary">
            {checked != null ? `${checked} checks run.` : ""}{" "}
            {skipped.length > 0 ? `${skipped.length} skipped.` : ""}
          </p>
        </div>
      </div>
    </div>
  );
}
