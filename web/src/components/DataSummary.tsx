import type { IngestCounts, ReviewFlag } from "../lib/types";
import { fmtNumber } from "../lib/format";
import { Badge } from "./Badge";

interface DataSummaryProps {
  counts: IngestCounts;
  reviewFlags?: ReviewFlag[];
}

// Counts are chunked into three discrete cards (Miller's law).
export function DataSummary({ counts, reviewFlags = [] }: DataSummaryProps) {
  const items = [
    { label: "Companies", value: counts.companies },
    { label: "Investors", value: counts.investors },
    { label: "Commitments", value: counts.commitments },
  ];
  return (
    <div className="space-y-4">
      <div
        role="status"
        className="rounded-card border border-accent/40 bg-accent/10 p-3 text-success-text"
      >
        <span aria-hidden="true" className="mr-2">
          ✓
        </span>
        Loaded {fmtNumber(counts.companies)} companies, {fmtNumber(counts.investors)} investors,{" "}
        {fmtNumber(counts.commitments)} commitments.
      </div>
      <dl className="grid grid-cols-3 gap-3">
        {items.map((it) => (
          <div key={it.label} className="rounded-card border border-border bg-surface-2 p-3">
            <dt className="label-text mb-2">{it.label}</dt>
            <dd className="tnum font-mono text-3xl font-semibold">{fmtNumber(it.value)}</dd>
          </div>
        ))}
      </dl>

      {reviewFlags.length > 0 && (
        <div>
          <h3 className="label-text mb-2">Advisory flags ({reviewFlags.length})</h3>
          <ul className="flex flex-wrap gap-2">
            {reviewFlags.slice(0, 30).map((f, i) => (
              <li key={i}>
                <Badge tone="warn">
                  {f.sheet} · row {f.row} · {f.field}: {f.message}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
