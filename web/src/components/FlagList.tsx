import { useState } from "react";
import type { Flag } from "../lib/types";
import { reconcileExplain } from "../lib/api";
import { fmtCurrency, fmtPct } from "../lib/format";
import { Badge } from "./Badge";
import { Spinner } from "./Spinner";

interface ExplainState {
  loading: boolean;
  text?: string;
  aiSkipped?: boolean;
  aiSkipReason?: string;
  error?: string;
}

function flagKey(f: Flag, i: number) {
  return `${f.deal}-${f.check}-${i}`;
}

export function FlagList({ flags }: { flags: Flag[] }) {
  // Accordion: only one open at a time.
  const [openKey, setOpenKey] = useState<string | null>(null);
  const [explanations, setExplanations] = useState<Record<string, ExplainState>>({});

  async function toggle(f: Flag, key: string) {
    if (openKey === key) {
      setOpenKey(null);
      return;
    }
    setOpenKey(key);
    if (!explanations[key]) {
      setExplanations((prev) => ({ ...prev, [key]: { loading: true } }));
      try {
        const res = await reconcileExplain(f);
        setExplanations((prev) => ({
          ...prev,
          [key]: {
            loading: false,
            text: res.explanation,
            aiSkipped: res.ai_skipped,
            aiSkipReason: res.ai_skip_reason,
          },
        }));
      } catch (e) {
        setExplanations((prev) => ({
          ...prev,
          [key]: { loading: false, error: e instanceof Error ? e.message : "Explain failed." },
        }));
      }
    }
  }

  if (flags.length === 0) {
    return <p className="text-sm text-text-secondary">No flags to review.</p>;
  }

  return (
    <ul className="space-y-3">
      {flags.map((f, i) => {
        const key = flagKey(f, i);
        const open = openKey === key;
        const ex = explanations[key];
        return (
          <li
            key={key}
            className="stagger-item rounded-card border border-border bg-surface-2 p-3"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="mb-1 flex flex-wrap items-center gap-2">
                  <span className="font-display text-base">{f.deal}</span>
                  <Badge tone={f.severity === "warn" ? "warn" : "info"}>{f.severity}</Badge>
                  <Badge tone="neutral">{f.check}</Badge>
                </div>
                <p className="text-sm text-text-secondary">{f.message}</p>
              </div>
              <button
                type="button"
                aria-expanded={open}
                aria-controls={`explain-${key}`}
                onClick={() => toggle(f, key)}
                className="hover-lift min-h-[44px] shrink-0 rounded-control border border-border px-3 text-sm font-semibold text-text hover:border-accent"
              >
                {open ? "Hide" : "Why?"}
              </button>
            </div>

            <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div>
                <dt className="label-text mb-1">Our value</dt>
                <dd className="tnum font-mono">{fmtCurrency(f.our_value)}</dd>
              </div>
              <div>
                <dt className="label-text mb-1">Provided</dt>
                <dd className="tnum font-mono">{fmtCurrency(f.provided_value)}</dd>
              </div>
              <div>
                <dt className="label-text mb-1">Gap</dt>
                <dd className="tnum font-mono">{fmtCurrency(f.gap)}</dd>
              </div>
              <div>
                <dt className="label-text mb-1">Gap %</dt>
                <dd className="tnum font-mono">{fmtPct(f.gap_pct)}</dd>
              </div>
            </dl>

            <div
              id={`explain-${key}`}
              role="region"
              aria-label={`Explanation for ${f.deal} ${f.check}`}
              className="accordion-body"
              style={{ maxHeight: open ? 400 : 0, opacity: open ? 1 : 0 }}
            >
              <div className="mt-3 border-t border-border pt-3">
                {ex?.loading && (
                  <div className="flex items-center gap-2 text-sm text-text-secondary">
                    <Spinner size={16} /> Generating explanation…
                  </div>
                )}
                {ex?.error && (
                  <p role="alert" className="text-sm text-error">
                    {ex.error}
                  </p>
                )}
                {ex?.text && <p className="text-sm text-text">{ex.text}</p>}
                {ex?.aiSkipped && (
                  <p className="mt-2 text-xs text-text-secondary">
                    Automated explanation unavailable
                    {ex.aiSkipReason ? ` — ${ex.aiSkipReason}` : ""}.
                  </p>
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
