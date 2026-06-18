import type { Holding } from "../../lib/chartData";
import { fmtCurrency, fmtMoic } from "../../lib/format";

interface TopHoldingsProps {
  holdings: Holding[];
  title?: string;
}

// Ranked horizontal bars by current value, labeled with value + MOIC.
export function TopHoldings({ holdings, title = "Largest holdings" }: TopHoldingsProps) {
  const max = holdings.length ? Math.max(...holdings.map((h) => h.value)) : 1;
  return (
    <div className="rounded-card border border-border bg-surface-2 p-3" aria-label={title} role="group">
      <h4 className="label-text mb-3">{title}</h4>
      {holdings.length === 0 ? (
        <p className="text-sm text-text-secondary">No holdings.</p>
      ) : (
        <ul className="space-y-2">
          {holdings.map((h, i) => (
            <li key={h.label} className="stagger-item flex items-center gap-3 text-sm">
              <span className="w-40 shrink-0 truncate font-medium text-text sm:w-52" title={h.label}>{h.label}</span>
              <span className="h-3.5 flex-1 rounded-sm bg-surface">
                <span
                  className="bar-fill block h-3.5 rounded-sm bg-accent"
                  style={{ width: `${(h.value / max) * 100}%`, opacity: i === 0 ? 1 : 0.82 }}
                />
              </span>
              <span className="tnum w-16 shrink-0 text-right text-text-secondary">{fmtCurrency(h.value)}</span>
              <span className="tnum w-12 shrink-0 text-right text-success-text">{fmtMoic(h.moic)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
