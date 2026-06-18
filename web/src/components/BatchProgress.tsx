import type { BatchStatus } from "../lib/types";
import { Badge } from "./Badge";

interface BatchProgressProps {
  status: BatchStatus;
}

export function BatchProgress({ status }: BatchProgressProps) {
  const total = Math.max(status.total, 1);
  const done = status.completed + status.failed_count;
  const pct = Math.round((done / total) * 100);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="tnum font-mono text-lg">
          {status.completed} of {status.total}
        </p>
        <Badge tone={status.status === "failed" ? "error" : "neutral"}>{status.status}</Badge>
      </div>
      <div
        role="progressbar"
        aria-valuenow={done}
        aria-valuemin={0}
        aria-valuemax={status.total}
        aria-label="Report generation progress"
        className="h-3 w-full overflow-hidden rounded-pill bg-surface-2"
      >
        <div
          className="progress-fill h-full rounded-pill bg-accent"
          style={{ width: `${pct}%` }}
        />
      </div>
      {status.failed_count > 0 && (
        <p className="text-sm text-error">{status.failed_count} failed.</p>
      )}
    </div>
  );
}
