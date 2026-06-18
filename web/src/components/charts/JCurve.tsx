import { useId } from "react";
import type { CashflowPoint } from "../../lib/types";
import { fmtCurrency } from "../../lib/format";

interface JCurveProps {
  points: CashflowPoint[];
}

const W = 600;
const H = 220;
const PAD = { l: 6, r: 10, t: 16, b: 22 };

// Cumulative net cash-flow curve (the J-curve), as inline SVG with a zero baseline.
export function JCurve({ points }: JCurveProps) {
  const titleId = useId();
  const descId = useId();
  const pts = (points ?? []).map((p) => ({ year: p.year, cum: p.cumulative }));

  if (pts.length < 2) {
    return (
      <div className="rounded-card border border-border bg-surface-2 p-3">
        <h4 className="label-text mb-2">Cumulative cash flow</h4>
        <p className="text-sm text-text-secondary">Not enough cash-flow history to chart.</p>
      </div>
    );
  }

  const cums = pts.map((p) => p.cum);
  const yMin = Math.min(0, ...cums);
  const yMax = Math.max(0, ...cums);
  const yRange = yMax - yMin || 1;
  const pad = yRange * 0.08;

  const x = (i: number) => PAD.l + (i / (pts.length - 1)) * (W - PAD.l - PAD.r);
  const y = (v: number) =>
    PAD.t + (1 - (v - (yMin - pad)) / (yRange + pad * 2)) * (H - PAD.t - PAD.b);

  const zeroY = y(0);
  const linePts = pts.map((p, i) => `${x(i)},${y(p.cum)}`).join(" ");
  const areaPath = `M ${x(0)},${zeroY} L ${pts.map((p, i) => `${x(i)},${y(p.cum)}`).join(" L ")} L ${x(pts.length - 1)},${zeroY} Z`;

  const last = pts[pts.length - 1];

  return (
    <div className="rounded-card border border-border bg-surface-2 p-3">
      <h4 className="label-text mb-3">Cumulative cash flow (J-curve)</h4>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-labelledby={`${titleId} ${descId}`}>
        <title id={titleId}>Cumulative net cash flow by year</title>
        <desc id={descId}>
          {pts.map((p) => `${p.year}: ${fmtCurrency(p.cum)}`).join("; ")}
        </desc>
        {/* zero baseline */}
        <line x1={PAD.l} y1={zeroY} x2={W - PAD.r} y2={zeroY} stroke="var(--color-border)" strokeWidth={1} strokeDasharray="4 3" />
        {/* area under the curve */}
        <path d={areaPath} fill="var(--color-accent)" fillOpacity={0.18} />
        {/* the curve, drawn on mount */}
        <polyline
          className="draw-on-mount"
          points={linePts}
          fill="none"
          stroke="#3F6212"
          strokeWidth={2.5}
          pathLength={1}
        />
        {pts.map((p, i) => (
          <circle key={p.year} cx={x(i)} cy={y(p.cum)} r={3} fill="#3F6212" />
        ))}
        {/* year ticks */}
        {pts.map((p, i) =>
          i % Math.ceil(pts.length / 8) === 0 || i === pts.length - 1 ? (
            <text key={`t-${p.year}`} x={x(i)} y={H - 6} textAnchor="middle" fontSize={9} fill="var(--color-text-secondary)">
              {p.year}
            </text>
          ) : null,
        )}
        {/* final value annotation */}
        <text x={x(pts.length - 1)} y={y(last.cum) - 8} textAnchor="end" fontSize={11} fontWeight={700} fill="var(--color-text)">
          {fmtCurrency(last.cum)}
        </text>
      </svg>
    </div>
  );
}
