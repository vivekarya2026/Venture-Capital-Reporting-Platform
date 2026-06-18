import { fmtCurrency, fmtMoic } from "../../lib/format";
import { valueBridge } from "../../lib/chartData";

interface ValueBridgeProps {
  invested: number;
  distributions: number;
  current: number;
}

// CSS stacked bar: Paid in vs (Distributions = DPI) + (Current value = RVPI) = Total (TVPI).
export function ValueBridge({ invested, distributions, current }: ValueBridgeProps) {
  const b = valueBridge(invested, distributions, current);
  const span = Math.max(b.invested, b.total) || 1;
  const w = (v: number) => `${Math.max(0, (v / span) * 100)}%`;

  return (
    <div
      className="rounded-card border border-border bg-surface-2 p-3"
      role="img"
      aria-label={`Value bridge: paid in ${fmtCurrency(invested)}, distributions ${fmtCurrency(distributions)}, current value ${fmtCurrency(current)}, total value ${fmtCurrency(b.total)} at ${fmtMoic(b.tvpi)} TVPI`}
    >
      <h4 className="label-text mb-3">Where value comes from</h4>

      <div className="space-y-2">
        <div className="flex items-center gap-3">
          <span className="w-20 shrink-0 text-xs text-text-secondary">Paid in</span>
          <div className="h-6 flex-1 rounded-sm bg-surface">
            <div className="bar-fill flex h-6 items-center rounded-sm bg-text-secondary px-2" style={{ width: w(b.invested) }}>
              <span className="tnum truncate text-xs font-semibold text-text">{fmtCurrency(b.invested)}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <span className="w-20 shrink-0 text-xs text-text-secondary">Total value</span>
          <div className="flex h-6 flex-1 overflow-hidden rounded-sm bg-surface">
            <div className="bar-fill flex h-6 items-center justify-center bg-accent-text px-1" style={{ width: w(b.distributions) }} title={`Distributions ${fmtCurrency(b.distributions)}`}>
              {b.distributions / span > 0.08 && <span className="tnum truncate text-xs font-semibold text-white">{fmtCurrency(b.distributions)}</span>}
            </div>
            <div className="bar-fill flex h-6 items-center justify-center bg-accent px-1" style={{ width: w(b.current) }} title={`Current value ${fmtCurrency(b.current)}`}>
              {b.current / span > 0.08 && <span className="tnum truncate text-xs font-semibold text-bg">{fmtCurrency(b.current)}</span>}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <span className="rounded-pill border border-accent/50 bg-accent/15 px-2.5 py-1 text-xs font-semibold text-success-text">
          {fmtMoic(b.tvpi)} TVPI
        </span>
        <span className="rounded-pill border border-border bg-surface px-2.5 py-1 text-xs font-semibold text-text-secondary">
          {fmtMoic(b.dpi)} DPI · distributed
        </span>
        <span className="rounded-pill border border-border bg-surface px-2.5 py-1 text-xs font-semibold text-text-secondary">
          {fmtMoic(b.rvpi)} RVPI · unrealized
        </span>
      </div>
    </div>
  );
}
