import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAppState } from "../lib/appState";
import { chat as chatApi, compute, reportBuilder } from "../lib/api";
import type { ReportBuilderResponse } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Badge } from "../components/Badge";
import { Spinner } from "../components/Spinner";
import { InvestorPicker } from "../components/InvestorPicker";

interface Msg {
  role: "user" | "assistant";
  text: string;
  grounded?: boolean;
  aiSkipped?: boolean;
}

export function ChatScreen() {
  const navigate = useNavigate();
  const { getRef, dataReady } = useAppState();

  const [tab, setTab] = useState<"chat" | "builder">("chat");
  const [scope, setScope] = useState<"portfolio" | "investor">("portfolio");
  const [investorNames, setInvestorNames] = useState<string[]>([]);
  const [selectedInvestor, setSelectedInvestor] = useState<string | null>(null);

  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [useWeb, setUseWeb] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const [builderInput, setBuilderInput] = useState("");
  const [builderBusy, setBuilderBusy] = useState(false);
  const [builderResult, setBuilderResult] = useState<ReportBuilderResponse | null>(null);
  const [builderErr, setBuilderErr] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);

  // Load investor names once a workbook is ready (for the investor scope picker).
  useEffect(() => {
    const ref = getRef();
    if (!ref) return;
    let cancelled = false;
    compute(ref)
      .then((d) => {
        if (!cancelled) setInvestorNames(d.investors.map((i) => i.name));
      })
      .catch(() => {
        /* names are optional; investor scope still usable once picked */
      });
    return () => {
      cancelled = true;
    };
  }, [getRef]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages]);

  async function send() {
    const ref = getRef();
    const q = input.trim();
    if (!q || !ref) return;
    if (scope === "investor" && !selectedInvestor) {
      setErr("Pick an investor to chat about their report, or switch to Portfolio.");
      return;
    }
    setMessages((m) => [...m, { role: "user", text: q }]);
    setInput("");
    setBusy(true);
    setErr(null);
    try {
      const res = await chatApi(
        ref,
        q,
        scope,
        scope === "investor" ? selectedInvestor ?? undefined : undefined,
        useWeb,
      );
      setMessages((m) => [
        ...m,
        { role: "assistant", text: res.answer, grounded: res.grounded, aiSkipped: res.ai_skipped },
      ]);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Chat failed.");
    } finally {
      setBusy(false);
    }
  }

  async function runBuilder() {
    const ref = getRef();
    const req = builderInput.trim();
    if (!req || !ref) return;
    setBuilderBusy(true);
    setBuilderErr(null);
    setBuilderResult(null);
    try {
      const res = await reportBuilder(ref, req);
      setBuilderResult(res);
    } catch (e) {
      setBuilderErr(e instanceof Error ? e.message : "Report builder failed.");
    } finally {
      setBuilderBusy(false);
    }
  }

  const filterChips = builderResult
    ? Object.entries(builderResult.filters).flatMap(([k, v]) =>
        Array.isArray(v)
          ? v.map((vv) => `${k}: ${String(vv)}`)
          : v != null && v !== ""
            ? [`${k}: ${String(v)}`]
            : [],
      )
    : [];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Chat</h1>
        <p className="mt-1 text-text-secondary">
          Ask about an investor&apos;s report or the whole portfolio. Answers are grounded in the
          computed figures.
        </p>
      </header>

      {!dataReady ? (
        <Card>
          <h2 className="label-text mb-2">No workbook loaded</h2>
          <p className="mb-4 text-sm text-text-secondary">
            Upload a quarter workbook on the Data step to use the assistant.
          </p>
          <Button onClick={() => navigate("/data")}>Go to Data →</Button>
        </Card>
      ) : (
        <>
          <div role="tablist" aria-label="Assistant" className="flex gap-1 border-b border-border">
            <button
              role="tab"
              aria-selected={tab === "chat"}
              onClick={() => setTab("chat")}
              className={`min-h-[44px] rounded-t-md px-4 text-sm font-semibold ${
                tab === "chat" ? "border-b-2 border-accent text-success-text" : "text-text-secondary hover:text-text"
              }`}
            >
              Q&amp;A
            </button>
            <button
              role="tab"
              aria-selected={tab === "builder"}
              onClick={() => setTab("builder")}
              className={`min-h-[44px] rounded-t-md px-4 text-sm font-semibold ${
                tab === "builder" ? "border-b-2 border-accent text-success-text" : "text-text-secondary hover:text-text"
              }`}
            >
              Report builder
            </button>
          </div>

          {tab === "chat" ? (
            <Card>
              {/* Scope selector */}
              <div className="mb-3 flex flex-wrap items-center gap-3">
                <div className="inline-flex rounded-control border border-border bg-surface-2 p-1">
                  {(["portfolio", "investor"] as const).map((s) => (
                    <button
                      key={s}
                      onClick={() => setScope(s)}
                      className={`min-h-[36px] rounded-control px-3 text-sm font-semibold capitalize ${
                        scope === s ? "bg-accent/15 text-success-text" : "text-text-secondary hover:text-text"
                      }`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
                {scope === "investor" && (
                  <div className="min-w-[240px] flex-1">
                    <InvestorPicker
                      investors={investorNames}
                      value={selectedInvestor}
                      onSelect={setSelectedInvestor}
                    />
                  </div>
                )}
              </div>

              <div
                ref={scrollRef}
                className="max-h-[50vh] min-h-[12rem] space-y-3 overflow-y-auto rounded-card border border-border bg-surface-2 p-3"
              >
                {messages.length === 0 && (
                  <p className="text-sm text-text-secondary">
                    {scope === "investor"
                      ? "Ask about this investor — e.g. “What is their largest position?”"
                      : "Ask about the portfolio — e.g. “Which deals have the highest MOIC?”"}
                  </p>
                )}
                {messages.map((m, i) => (
                  <div
                    key={i}
                    className={`max-w-[90%] rounded-card px-3 py-2 text-sm ${
                      m.role === "user" ? "ml-auto bg-accent/15 text-text" : "bg-surface text-text"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.text}</p>
                    {m.role === "assistant" && (
                      <div className="mt-2 flex gap-2">
                        {m.grounded === false && <Badge tone="warn">Not grounded</Badge>}
                        {m.aiSkipped && <Badge tone="neutral">AI unavailable</Badge>}
                      </div>
                    )}
                  </div>
                ))}
                {busy && (
                  <div className="flex items-center gap-2 text-sm text-text-secondary">
                    <Spinner size={16} /> Thinking…
                  </div>
                )}
                {err && (
                  <p role="alert" className="text-sm text-error">
                    {err}
                  </p>
                )}
              </div>

              <form
                className="mt-3 space-y-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  send();
                }}
              >
                <div className="flex gap-2">
                  <input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    disabled={busy}
                    placeholder="Ask a question…"
                    aria-label="Ask the assistant"
                    className="min-h-[44px] flex-1 rounded-control border border-border bg-surface-2 px-3 text-sm text-text placeholder:text-text-secondary"
                  />
                  <Button type="submit" disabled={busy || !input.trim()}>
                    Send
                  </Button>
                </div>
                <label className="flex items-center gap-2 text-xs text-text-secondary">
                  <input
                    type="checkbox"
                    checked={useWeb}
                    onChange={(e) => setUseWeb(e.target.checked)}
                    disabled={busy}
                    className="h-4 w-4 accent-[color:var(--color-accent)]"
                  />
                  Use web (Tavily) — fetches live context; the question leaves this machine
                </label>
              </form>
            </Card>
          ) : (
            <Card>
              <p className="mb-3 text-sm text-text-secondary">
                Describe a report in plain English — e.g. “all my Fintech exits”.
              </p>
              <form
                className="flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  runBuilder();
                }}
              >
                <input
                  value={builderInput}
                  onChange={(e) => setBuilderInput(e.target.value)}
                  disabled={builderBusy}
                  placeholder="all my Fintech exits"
                  aria-label="Describe the report"
                  className="min-h-[44px] flex-1 rounded-control border border-border bg-surface-2 px-3 text-sm text-text placeholder:text-text-secondary"
                />
                <Button type="submit" loading={builderBusy} disabled={!builderInput.trim()}>
                  Build
                </Button>
              </form>
              {builderErr && (
                <p role="alert" className="mt-3 text-sm text-error">
                  {builderErr}
                </p>
              )}
              {builderResult && (
                <div className="mt-4 space-y-3">
                  {builderResult.clarifying_question && (
                    <div className="rounded-card border border-warn/40 bg-warn/10 p-3 text-sm text-text">
                      <span className="label-text mb-1 block text-warn">Clarify</span>
                      {builderResult.clarifying_question}
                    </div>
                  )}
                  <div>
                    <span className="label-text mb-2 block">Proposed filters</span>
                    {filterChips.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {filterChips.map((c, i) => (
                          <Badge key={i} tone="accent">
                            {c}
                          </Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-sm text-text-secondary">No filters proposed.</p>
                    )}
                  </div>
                  {builderResult.note && (
                    <p className="text-xs text-text-secondary">{builderResult.note}</p>
                  )}
                  {builderResult.ai_skipped && <Badge tone="neutral">AI unavailable</Badge>}
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
