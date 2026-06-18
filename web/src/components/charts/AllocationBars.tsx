import type { Slice } from "../../lib/types";
import { fmtCurrency, fmtPct } from "../../lib/format";
import { PALETTE } from "../../lib/chartData";

interface AllocationBarsProps {
  title: string;
  slices: Slice[];
}

// Horizontal allocation bars — drop-in replacement for AllocationDonut (same props).
// Visible labels + values, so it reads without color.
export function AllocationBars({ title, slices }: AllocationBarsProps) {
  const rows = slices.filter((s) => s.amount > 0).sort((a, b) => b.amount - a.amount);
  const max = rows.length ? Math.max(...rows.map((s) => s.amount)) : 1;

  return (
    <div className="rounded-card border border-border bg-surface-2 p-3" aria-label={title} role="group">
      <h4 className="label-text mb-3">{title}</h4>
      {rows.length === 0 ? (
        <p className="text-sm text-text-secondary">No allocation data.</p>
      ) : (
        <ul className="space-y-2">
          {rows.map((s, i) => (
            <li key={s.label} className="flex items-center gap-2 text-sm">
              <span className="w-28 shrink-0 truncate text-text" title={s.label}>{s.label}</span>
              <span className="h-3 flex-1 rounded-sm bg-surface">
                <span
                  className="bar-fill block h-3 rounded-sm"
                  style={{ width: `${(s.amount / max) * 100}%`, background: PALETTE[i % PALETTE.length] }}
                />
              </span>
              <span className="tnum w-16 shrink-0 text-right text-text-secondary">{fmtCurrency(s.amount)}</span>
              <span className="tnum w-10 shrink-0 text-right text-text-secondary">{fmtPct(s.pct)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
