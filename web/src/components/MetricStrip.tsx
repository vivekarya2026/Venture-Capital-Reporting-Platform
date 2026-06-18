import type { ReactNode } from "react";
import { Tooltip } from "./Tooltip";

export interface Metric {
  label: string;
  value: string;
  tooltip?: string;
  emphasis?: boolean;
}

function MetricCard({ metric }: { metric: Metric }) {
  const labelNode: ReactNode = metric.tooltip ? (
    <Tooltip label={metric.tooltip}>{metric.label}</Tooltip>
  ) : (
    metric.label
  );
  return (
    <div className="rounded-card border border-border bg-surface-2 p-3">
      <dt className="label-text mb-2">{labelNode}</dt>
      <dd
        className={`tnum font-mono font-semibold ${
          metric.emphasis ? "text-2xl text-success-text" : "text-2xl text-text"
        }`}
      >
        {metric.value}
      </dd>
    </div>
  );
}

interface MetricStripProps {
  metrics: Metric[];
  title?: string;
}

export function MetricStrip({ metrics, title }: MetricStripProps) {
  return (
    <section aria-label={title ?? "Key metrics"}>
      {title && <h3 className="label-text mb-3">{title}</h3>}
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {metrics.map((m) => (
          <MetricCard key={m.label} metric={m} />
        ))}
      </dl>
    </section>
  );
}
