import { useId } from "react";
import type { Slice } from "../lib/types";
import { fmtCurrency, fmtPct } from "../lib/format";
import { PALETTE } from "../lib/chartData";

// Color is never the only signal — every slice is also labeled in the table
// fallback beneath the chart. PALETTE is shared via lib/chartData.

function polar(cx: number, cy: number, r: number, angle: number) {
  const a = (angle - 90) * (Math.PI / 180);
  return { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
}

function arcPath(cx: number, cy: number, rOuter: number, rInner: number, start: number, end: number) {
  // Guard against a single 100% slice creating a degenerate (start===end) arc.
  const sweep = end - start;
  const e = sweep >= 360 ? start + 359.999 : end;
  const p1 = polar(cx, cy, rOuter, start);
  const p2 = polar(cx, cy, rOuter, e);
  const p3 = polar(cx, cy, rInner, e);
  const p4 = polar(cx, cy, rInner, start);
  const large = e - start > 180 ? 1 : 0;
  return [
    `M ${p1.x} ${p1.y}`,
    `A ${rOuter} ${rOuter} 0 ${large} 1 ${p2.x} ${p2.y}`,
    `L ${p3.x} ${p3.y}`,
    `A ${rInner} ${rInner} 0 ${large} 0 ${p4.x} ${p4.y}`,
    "Z",
  ].join(" ");
}

interface DonutProps {
  title: string;
  slices: Slice[];
}

export function AllocationDonut({ title, slices }: DonutProps) {
  const titleId = useId();
  const descId = useId();
  const nonEmpty = slices.filter((s) => s.amount > 0);

  if (nonEmpty.length === 0) {
    return (
      <div className="rounded-card border border-border bg-surface-2 p-3">
        <h4 className="label-text mb-2">{title}</h4>
        <p className="text-sm text-text-secondary">No allocation data.</p>
      </div>
    );
  }

  const size = 200;
  const cx = size / 2;
  const cy = size / 2;
  const rOuter = 92;
  const rInner = 58;
  const total = nonEmpty.reduce((acc, s) => acc + s.amount, 0);

  let cursor = 0;
  const segments = nonEmpty.map((s, i) => {
    const start = (cursor / total) * 360;
    cursor += s.amount;
    const end = (cursor / total) * 360;
    return { slice: s, color: PALETTE[i % PALETTE.length], path: arcPath(cx, cy, rOuter, rInner, start, end) };
  });

  return (
    <div className="rounded-card border border-border bg-surface-2 p-3">
      <h4 className="label-text mb-3">{title}</h4>
      {/* Donut stacked above a full-width legend: side-by-side is too narrow for
          full labels when two donuts share a row, so stacking keeps both the
          labels and the numeric columns readable at every width. */}
      <div className="flex flex-col items-stretch gap-4">
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          role="img"
          aria-labelledby={`${titleId} ${descId}`}
          className="mx-auto shrink-0"
        >
          <title id={titleId}>{title}</title>
          <desc id={descId}>
            {nonEmpty
              .map((s) => `${s.label}: ${fmtPct(s.pct)} (${fmtCurrency(s.amount)})`)
              .join("; ")}
          </desc>
          {segments.map((seg) => (
            <path
              key={seg.slice.label}
              d={seg.path}
              fill={seg.color}
              stroke="var(--color-surface-2)"
              strokeWidth={2}
            />
          ))}
        </svg>

        {/* Data-table fallback — text labels, not color alone. Full-width below
            the donut: labels stay whole and the numeric columns shrink-to-fit. */}
        <table className="w-full text-sm">
          <caption className="sr-only">{title} breakdown</caption>
          <thead>
            <tr className="label-text text-text-secondary">
              <th scope="col" className="py-1 text-left font-semibold">
                Segment
              </th>
              <th scope="col" className="w-px whitespace-nowrap py-1 pl-3 text-right font-semibold">
                Amount
              </th>
              <th scope="col" className="w-px whitespace-nowrap py-1 pl-3 text-right font-semibold">
                %
              </th>
            </tr>
          </thead>
          <tbody>
            {segments.map((seg) => (
              <tr key={seg.slice.label} className="border-t border-border">
                <th scope="row" className="py-1 text-left font-normal">
                  <span className="flex items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm"
                      style={{ background: seg.color }}
                    />
                    <span className="truncate" title={seg.slice.label}>
                      {seg.slice.label}
                    </span>
                  </span>
                </th>
                <td className="tnum w-px whitespace-nowrap py-1 pl-3 text-right">
                  {fmtCurrency(seg.slice.amount)}
                </td>
                <td className="tnum w-px whitespace-nowrap py-1 pl-3 text-right text-text-secondary">
                  {fmtPct(seg.slice.pct)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
