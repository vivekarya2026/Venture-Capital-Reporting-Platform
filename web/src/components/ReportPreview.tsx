import { useEffect, useRef, useState } from "react";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { investor as fetchInvestor, narrate, renderPdf } from "../lib/api";
import type { InvestorDetail, NarrateResponse } from "../lib/types";
import { fmtCurrency, fmtMoic, fmtPct } from "../lib/format";
import { MetricStrip, type Metric } from "./MetricStrip";
import { AllocationBars, ConcentrationHeatmap, JCurve, MoicLollipop, TopHoldings, ValueBridge } from "./charts";
import { moicFromPositions, positionsCrossTab, topHoldingsFromPositions } from "../lib/chartData";
import { NarrativeBlock } from "./NarrativeBlock";
import { PdfPreview } from "./PdfPreview";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { Skeleton } from "./Skeleton";
import { METRIC_DEFINITIONS } from "./Tooltip";

export function ReportPreview({ investorName }: { investorName: string }) {
  const { getRef } = useAppState();
  const toast = useToast();

  const [detail, setDetail] = useState<InvestorDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [narr, setNarr] = useState<NarrateResponse | null>(null);
  const [narrLoading, setNarrLoading] = useState(false);
  const [narrError, setNarrError] = useState<string | null>(null);

  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pdfBusy, setPdfBusy] = useState(false);
  const pdfUrlRef = useRef<string | null>(null);

  useEffect(() => {
    const ref = getRef();
    if (!ref) return;
    let cancelled = false;

    setLoading(true);
    setError(null);
    setDetail(null);
    fetchInvestor(ref, investorName)
      .then((d) => {
        if (!cancelled) setDetail(d);
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load investor.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    setNarrLoading(true);
    setNarr(null);
    setNarrError(null);
    narrate(ref, "investor", investorName)
      .then((n) => {
        if (!cancelled) setNarr(n);
      })
      .catch((e) => {
        if (!cancelled) setNarrError(e instanceof Error ? e.message : "Narrative failed.");
      })
      .finally(() => {
        if (!cancelled) setNarrLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [investorName, getRef]);

  // Clean up PDF object URL on unmount or investor change.
  useEffect(() => {
    return () => {
      if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
    };
  }, []);

  async function previewPdf() {
    const ref = getRef();
    if (!ref) return;
    setPdfBusy(true);
    try {
      const blob = await renderPdf(ref, investorName);
      if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
      const url = URL.createObjectURL(blob);
      pdfUrlRef.current = url;
      setPdfUrl(url);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "PDF render failed.");
    } finally {
      setPdfBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <p role="alert" className="text-sm text-error">
        {error}
      </p>
    );
  }

  if (!detail) return null;

  const metrics: Metric[] = [
    { label: "Capital Invested", value: fmtCurrency(detail.paid_in) },
    { label: "Current Value", value: fmtCurrency(detail.current_value) },
    { label: "Distributions", value: fmtCurrency(detail.distributions) },
    { label: "IRR", value: fmtPct(detail.irr), tooltip: METRIC_DEFINITIONS.IRR, emphasis: true },
    { label: "MOIC", value: fmtMoic(detail.moic), tooltip: METRIC_DEFINITIONS.MOIC, emphasis: true },
  ];

  return (
    <div className="space-y-5">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-display text-display-sm">{detail.name}</h3>
          <Badge tone={detail.is_active ? "success" : "neutral"}>
            {detail.is_active ? "Active" : "Inactive"}
          </Badge>
        </div>
        <p className="mt-1 text-sm text-text-secondary">
          {detail.email || "no email"} · {detail.entity_type} · {detail.n_positions} position
          {detail.n_positions === 1 ? "" : "s"}
        </p>
      </div>

      <MetricStrip metrics={metrics} />

      <ValueBridge invested={detail.paid_in} distributions={detail.distributions} current={detail.current_value} />
      <JCurve points={detail.cashflow_timeline ?? []} />
      <TopHoldings holdings={topHoldingsFromPositions(detail.positions)} />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AllocationBars title="Allocation by industry" slices={detail.allocation_by_industry} />
        <AllocationBars title="Allocation by stage" slices={detail.allocation_by_stage} />
      </div>

      <MoicLollipop items={moicFromPositions(detail.positions)} />
      <ConcentrationHeatmap data={positionsCrossTab(detail.positions)} />

      {detail.positions.length > 0 && (
        <div className="overflow-x-auto rounded-card border border-border bg-surface-2">
          <table className="w-full text-sm">
            <caption className="sr-only">Positions for {detail.name}</caption>
            <thead>
              <tr className="label-text text-text-secondary">
                <th scope="col" className="p-2 text-left">Company</th>
                <th scope="col" className="p-2 text-left">Stage</th>
                <th scope="col" className="p-2 text-right">Commitment</th>
                <th scope="col" className="p-2 text-right">Current value</th>
                <th scope="col" className="p-2 text-right">Distributions</th>
                <th scope="col" className="p-2 text-right">MOIC</th>
              </tr>
            </thead>
            <tbody>
              {detail.positions.map((p, i) => (
                <tr key={`${p.company}-${i}`} className="border-t border-border">
                  <th scope="row" className="whitespace-nowrap p-2 text-left font-normal">{p.company}</th>
                  <td className="p-2">{p.stage}</td>
                  <td className="tnum p-2 text-right">{fmtCurrency(p.commitment)}</td>
                  <td className="tnum p-2 text-right">{fmtCurrency(p.current_value)}</td>
                  <td className="tnum p-2 text-right">{fmtCurrency(p.distributions)}</td>
                  <td className="tnum p-2 text-right">{fmtMoic(p.moic)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <NarrativeBlock
        loading={narrLoading}
        narrative={narr?.narrative}
        aiSkipped={narr?.ai_skipped}
        aiSkipReason={narr?.ai_skip_reason}
        error={narrError}
      />

      <div>
        <Button onClick={previewPdf} loading={pdfBusy} variant="secondary">
          Preview PDF
        </Button>
      </div>

      <PdfPreview url={pdfUrl} title={`Statement preview — ${detail.name}`} />
    </div>
  );
}
