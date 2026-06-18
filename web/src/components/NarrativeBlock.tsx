import { Skeleton } from "./Skeleton";

interface NarrativeBlockProps {
  loading: boolean;
  narrative?: string;
  aiSkipped?: boolean;
  aiSkipReason?: string;
  error?: string | null;
  title?: string;
}

export function NarrativeBlock({
  loading,
  narrative,
  aiSkipped,
  aiSkipReason,
  error,
  title = "Narrative",
}: NarrativeBlockProps) {
  return (
    <div className="rounded-card border border-border bg-surface-2 p-3">
      <h4 className="label-text mb-3">{title}</h4>
      {loading && (
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-4/5" />
        </div>
      )}
      {!loading && error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
      {!loading && !error && narrative && (
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-text">{narrative}</p>
      )}
      {!loading && !error && !narrative && !aiSkipped && (
        <p className="text-sm text-text-secondary">No narrative available.</p>
      )}
      {!loading && aiSkipped && (
        <p className="mt-2 text-xs text-text-secondary">
          Automated summary unavailable{aiSkipReason ? ` — ${aiSkipReason}` : ""}.
        </p>
      )}
    </div>
  );
}
