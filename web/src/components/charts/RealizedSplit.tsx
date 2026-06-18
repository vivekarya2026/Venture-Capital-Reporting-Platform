import type { SplitBucket } from "../../lib/chartData";
import { fmtCurrency } from "../../lib/format";

interface RealizedSplitProps {
  realized: SplitBucket;
  unrealized: SplitBucket;
}

// Realized (exited) vs unrealized (active) value as a single split bar + legend.
// Honest naming — there are no per-deal exit dates, so this is a split, not a timeline.
export function RealizedSplit({ realized, unrealized }: RealizedSplitProps) {
  const total = realized.value + unrealized.value || 1;
  const rPct = (realized.value / total) * 100;
  const uPct = (unrealized.value / total) * 100;

  return (
    <div
      className="rounded-card border border-border bg-surface-2 p-3"
      role="img"
      aria-label={`Realized ${fmtCurrency(realized.value)} across ${realized.count} deals; unrealized ${fmtCurrency(unrealized.value)} across ${unrealized.count} deals`}
    >
      <h4 className="label-text mb-3">Realized vs unrealized</h4>
      <div className="flex h-6 overflow-hidden rounded-sm bg-surface">
        <div className="bar-fill h-6 bg-accent-text" style={{ width: `${rPct}%` }} title="Realized" />
        <div className="bar-fill h-6 bg-accent" style={{ width: `${uPct}%` }} title="Unrealized" />
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-accent-text" aria-hidden="true" />
            <span className="text-text-secondary">Realized · {realized.count} deal{realized.count === 1 ? "" : "s"}</span>
          </div>
          <div className="tnum mt-1 font-mono text-lg text-text">{fmtCurrency(realized.value)}</div>
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-accent" aria-hidden="true" />
            <span className="text-text-secondary">Unrealized · {unrealized.count} deal{unrealized.count === 1 ? "" : "s"}</span>
          </div>
          <div className="tnum mt-1 font-mono text-lg text-text">{fmtCurrency(unrealized.value)}</div>
        </div>
      </div>
    </div>
  );
}
