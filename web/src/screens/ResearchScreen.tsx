import { useState } from "react";
import { Link } from "react-router-dom";
import { research as researchApi } from "../lib/api";
import type { ResearchResponse } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Badge } from "../components/Badge";
import { Spinner } from "../components/Spinner";
import { NarrativeBlock } from "../components/NarrativeBlock";

function domain(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function ResearchScreen() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<ResearchResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    const q = question.trim();
    if (!q) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await researchApi(q);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Research failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Research</h1>
        <p className="mt-1 text-text-secondary">
          Ask a web-grounded question. Answers cite their sources. Requires a Tavily key in{" "}
          <Link to="/settings" className="text-success-text underline-offset-2 hover:underline">
            Settings
          </Link>
          ; queries leave this machine.
        </p>
      </header>

      <Card>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <label className="block">
            <span className="label-text mb-1 block">Question</span>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={3}
              placeholder="e.g. What is the latest funding news for our top portfolio companies?"
              aria-label="Research question"
              className="w-full rounded-control border border-border bg-surface-2 px-3 py-2 text-sm text-text placeholder:text-text-secondary"
            />
          </label>
          <Button type="submit" loading={busy} disabled={!question.trim()}>
            Research
          </Button>
        </form>
      </Card>

      {busy && (
        <p className="flex items-center gap-2 text-sm text-text-secondary">
          <Spinner size={16} /> Searching the web…
        </p>
      )}

      {error && (
        <Card>
          <p role="alert" className="text-sm text-error">
            {error}
          </p>
          <p className="mt-2 text-sm text-text-secondary">
            If no Tavily key is set, add one in{" "}
            <Link to="/settings" className="text-success-text underline-offset-2 hover:underline">
              Settings
            </Link>
            .
          </p>
        </Card>
      )}

      {result && (
        <>
          <NarrativeBlock
            loading={false}
            title="Answer"
            narrative={result.answer}
            aiSkipped={result.ai_skipped}
            aiSkipReason={result.ai_skip_reason}
          />

          <Card>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="label-text">Sources</h2>
              {!result.web_used && <Badge tone="warn">Not web-grounded</Badge>}
            </div>
            {result.sources.length > 0 ? (
              <ul className="space-y-3">
                {result.sources.map((s, i) => (
                  <li key={`${s.url}-${i}`} className="stagger-item">
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm font-semibold text-success-text underline-offset-2 hover:underline"
                    >
                      <span className="tnum mr-1 text-text-secondary">[{i + 1}]</span>
                      {s.title}
                    </a>
                    <p className="text-xs text-text-secondary">{domain(s.url)}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-secondary">
                No sources retrieved. Set a Tavily API key in Settings to enable web research.
              </p>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
