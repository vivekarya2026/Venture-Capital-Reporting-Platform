import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAppState } from "../lib/appState";
import { compute, investor as fetchInvestor } from "../lib/api";
import type { ComputeResponse, InvestorDetail } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { Badge } from "../components/Badge";
import { Skeleton } from "../components/Skeleton";
import { InvestorPicker } from "../components/InvestorPicker";
import { ExportPdfButton } from "../components/ExportPdfButton";
import {
  AllocationBars, ConcentrationHeatmap, JCurve, KpiHero, MoicLollipop, RealizedSplit,
  TopHoldings, ValueBridge,
} from "../components/charts";
import { fmtCurrency, fmtMoic, fmtPct } from "../lib/format";
import {
  dealsCrossTab, moicFromDeals, moicFromPositions, positionsCrossTab, realizedSplit,
  topHoldingsFromDeals, topHoldingsFromPositions, valueBridge,
} from "../lib/chartData";

type Mode = "syndicate" | "investor";

export function DashboardScreen() {
  const navigate = useNavigate();
  const { dataReady, getRef, quarterLabel } = useAppState();

  const [mode, setMode] = useState<Mode>("syndicate");
  const [data, setData] = useState<ComputeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<InvestorDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    if (!dataReady) return;
    const ref = getRef();
    if (!ref) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    compute(ref)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load overview.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [dataReady, getRef]);

  useEffect(() => {
    if (mode !== "investor" || !selected) return;
    const ref = getRef();
    if (!ref) return;
    let cancelled = false;
    setDetailLoading(true);
    setDetail(null);
    fetchInvestor(ref, selected)
      .then((d) => { if (!cancelled) setDetail(d); })
      .catch(() => { if (!cancelled) setDetail(null); })
      .finally(() => { if (!cancelled) setDetailLoading(false); });
    return () => { cancelled = true; };
  }, [mode, selected, getRef]);

  // ---- Empty state ----
  if (!dataReady) {
    return (
      <div className="space-y-6">
        <header>
          <h1 className="text-display-md font-display">Dashboard</h1>
          <p className="mt-1 text-text-secondary">Portfolio overview for the current quarter.</p>
        </header>
        <Card>
          <h2 className="label-text mb-2">No workbook loaded</h2>
          <p className="mb-4 text-sm text-text-secondary">
            Upload a quarter workbook on the Data step to see the syndicate and investor dashboards.
          </p>
          <Button onClick={() => navigate("/data")}>Go to Data →</Button>
        </Card>
      </div>
    );
  }

  const investorNames = data?.investors.map((i) => i.name) ?? [];

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-display-md font-display">Dashboard</h1>
          <Badge tone="info">{quarterLabel}</Badge>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <div
            role="tablist"
            aria-label="Dashboard view"
            className="inline-flex items-center gap-1 rounded-control border border-border bg-surface-2 p-1"
          >
            {(["syndicate", "investor"] as const).map((m) => (
              <button
                key={m}
                role="tab"
                aria-selected={mode === m}
                onClick={() => setMode(m)}
                className={`min-h-[36px] rounded-control px-4 text-sm font-semibold capitalize transition-colors ${
                  mode === m
                    ? "bg-accent text-bg shadow"
                    : "text-text-secondary hover:text-text"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
          <ExportPdfButton mode={mode} investorName={selected} />
        </div>
      </header>

      {mode === "investor" && (
        <Card>
          <InvestorPicker investors={investorNames} value={selected} onSelect={setSelected} />
        </Card>
      )}

      {loading && (
        <div className="space-y-3">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      )}

      {error && (
        <Card><p role="alert" className="text-error">{error}</p></Card>
      )}

      {!loading && data && mode === "syndicate" && <SyndicateView data={data} />}

      {mode === "investor" && !selected && (
        <Card><p className="text-sm text-text-secondary">Select an investor to see their dashboard.</p></Card>
      )}
      {mode === "investor" && selected && detailLoading && (
        <Skeleton className="h-40 w-full" />
      )}
      {mode === "investor" && detail && <InvestorView detail={detail} />}
    </div>
  );
}

// ---- Syndicate (fund) view (leads with data; reconciliation lives in its own tab) ----
function SyndicateView({ data }: { data: ComputeResponse }) {
  const p = data.portfolio;
  const b = valueBridge(p.total_invested, p.total_distributions, p.total_current_value);
  const tiles = [
    { label: "Gross MOIC", value: fmtMoic(p.gross_moic) },
    { label: "Gross IRR", value: fmtPct(p.gross_irr) },
    { label: "DPI", value: fmtMoic(b.dpi) },
    { label: "RVPI", value: fmtMoic(b.rvpi) },
  ];
  const split = realizedSplit(p.deals);
  return (
    <>
      <KpiHero
        primaryLabel="Total value"
        primaryValue={fmtCurrency(b.total)}
        primaryNote={`${fmtMoic(b.tvpi)} TVPI on ${fmtCurrency(p.total_invested)} invested · ${p.deals.length} companies`}
        tiles={tiles}
      />
      <ValueBridge invested={p.total_invested} distributions={p.total_distributions} current={p.total_current_value} />
      <JCurve points={p.cashflow_timeline ?? []} />
      <TopHoldings holdings={topHoldingsFromDeals(p.deals)} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AllocationBars title="Allocation by industry" slices={p.allocation_by_industry} />
        <AllocationBars title="Allocation by stage" slices={p.allocation_by_stage} />
      </div>
      <MoicLollipop items={moicFromDeals(p.deals)} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <RealizedSplit realized={split.realized} unrealized={split.unrealized} />
        <ConcentrationHeatmap data={dealsCrossTab(p.deals)} />
      </div>
    </>
  );
}

// ---- Investor view (no reconciliation / realized-split — positions lack status) ----
function InvestorView({ detail }: { detail: InvestorDetail }) {
  const b = valueBridge(detail.paid_in, detail.distributions, detail.current_value);
  const tiles = [
    { label: "Net MOIC", value: fmtMoic(detail.moic) },
    { label: "Net IRR", value: fmtPct(detail.irr) },
    { label: "DPI", value: fmtMoic(b.dpi) },
    { label: "RVPI", value: fmtMoic(b.rvpi) },
  ];
  return (
    <>
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-display-sm">{detail.name}</h2>
          <Badge tone={detail.is_active ? "success" : "neutral"}>{detail.is_active ? "Active" : "Inactive"}</Badge>
        </div>
        <p className="mt-1 text-sm text-text-secondary">
          {detail.email || "no email"} · {detail.entity_type} · {detail.n_positions} position
          {detail.n_positions === 1 ? "" : "s"}
        </p>
      </div>
      <KpiHero
        primaryLabel="Total value"
        primaryValue={fmtCurrency(b.total)}
        primaryNote={`${fmtMoic(b.tvpi)} TVPI on ${fmtCurrency(detail.paid_in)} invested`}
        tiles={tiles}
      />
      <ValueBridge invested={detail.paid_in} distributions={detail.distributions} current={detail.current_value} />
      <JCurve points={detail.cashflow_timeline ?? []} />
      <TopHoldings holdings={topHoldingsFromPositions(detail.positions)} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AllocationBars title="Allocation by industry" slices={detail.allocation_by_industry} />
        <AllocationBars title="Allocation by stage" slices={detail.allocation_by_stage} />
      </div>
      <MoicLollipop items={moicFromPositions(detail.positions)} />
      <ConcentrationHeatmap data={positionsCrossTab(detail.positions)} />
    </>
  );
}
