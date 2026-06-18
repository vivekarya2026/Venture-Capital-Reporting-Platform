import type { MoicItem } from "../../lib/chartData";
import { fmtMoic } from "../../lib/format";

interface MoicLollipopProps {
  items: MoicItem[];
  baseline?: number;
  title?: string;
}

// Per-deal MOIC, ranked high→low. A LOG x-scale spreads the tight 0.75–1.5x
// cluster across the width (so one 10x outlier doesn't bunch everything at the
// baseline), and each value label sits beside its own dot (no dead middle).
export function MoicLollipop({ items, baseline = 1, title = "Return multiple by deal" }: MoicLollipopProps) {
  const ranked = [...items]
    .filter((i) => Number.isFinite(i.moic) && i.moic > 0)
    .sort((a, b) => b.moic - a.moic);

  // Log domain padded a touch on each side so the min/max dots aren't flush to the edges.
  const vals = ranked.map((i) => i.moic).concat(baseline);
  const lnLo = Math.log(Math.min(...vals)) - 0.12;
  const lnHi = Math.log(Math.max(...vals)) + 0.12;
  const span = lnHi - lnLo || 1;
  const pct = (v: number) => ((Math.log(v) - lnLo) / span) * 100;

  return (
    <div className="rounded-card border border-border bg-surface-2 p-3" aria-label={title} role="group">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h4 className="label-text">{title}</h4>
        <span className="text-xs text-text-secondary">Dashed line = 1.0&times; break-even &middot; log scale</span>
      </div>
      {ranked.length === 0 ? (
        <p className="text-sm text-text-secondary">No MOIC data.</p>
      ) : (
        <ul>
          {ranked.map((it) => {
            const below = it.moic < baseline;
            const color = below ? "var(--color-error)" : "var(--color-accent)";
            const dot = pct(it.moic);
            const base = pct(baseline);
            const lo = Math.min(dot, base);
            const hi = Math.max(dot, base);
            const labelLeft = dot > 78; // flip label to the left near the right edge
            return (
              <li
                key={it.label}
                className="hover-lift flex items-center gap-3 rounded-control px-2 py-1 text-sm odd:bg-bg/40"
              >
                <span className="w-40 shrink-0 truncate font-medium text-text sm:w-52" title={it.label}>
                  {it.label}
                </span>
                <span className="relative h-6 flex-1">
                  {/* break-even reference */}
                  <span
                    className="absolute bottom-0 top-0 w-px border-l border-dashed border-text-secondary/60"
                    style={{ left: `${base}%` }}
                    aria-hidden="true"
                  />
                  {/* stem from baseline to value */}
                  <span
                    className="absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full"
                    style={{ left: `${lo}%`, width: `${hi - lo}%`, background: color, opacity: 0.85 }}
                  />
                  {/* glowing dot */}
                  <span
                    className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-surface-2"
                    style={{ left: `${dot}%`, background: color, boxShadow: `0 0 8px ${color}` }}
                  />
                  {/* value label hugging the dot */}
                  <span
                    className="tnum absolute top-1/2 -translate-y-1/2 font-semibold"
                    style={{
                      left: labelLeft ? undefined : `${dot}%`,
                      right: labelLeft ? `${100 - dot}%` : undefined,
                      marginLeft: labelLeft ? undefined : 10,
                      marginRight: labelLeft ? 10 : undefined,
                      color,
                    }}
                  >
                    {fmtMoic(it.moic)}
                  </span>
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
