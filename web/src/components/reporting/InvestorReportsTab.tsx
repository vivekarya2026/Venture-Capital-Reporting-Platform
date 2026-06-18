import { useEffect, useState } from "react";
import { useAppState } from "../../lib/appState";
import { compute } from "../../lib/api";
import type { ComputeResponse } from "../../lib/types";
import { Card } from "../Card";
import { Skeleton } from "../Skeleton";
import { InvestorPicker } from "../InvestorPicker";
import { ReportPreview } from "../ReportPreview";
import { InvestorCompose } from "../InvestorCompose";
import { ExportAllButton } from "../ExportAllButton";

// Per-investor report: pick an investor, preview their statement + render the PDF.
export function InvestorReportsTab() {
  const { getRef } = useAppState();
  const [data, setData] = useState<ComputeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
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
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load investors.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [getRef]);

  if (loading) return <Skeleton className="h-40 w-full" />;
  if (error)
    return (
      <Card>
        <p role="alert" className="text-error">
          {error}
        </p>
      </Card>
    );

  const names = data?.investors.map((i) => i.name) ?? [];

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="label-text mb-1">All investor statements</h2>
            <p className="text-sm text-text-secondary">Generate and download every investor's PDF as a zip.</p>
          </div>
          <ExportAllButton />
        </div>
      </Card>

      <Card>
        <h2 className="label-text mb-3">Investor statement preview</h2>
        <InvestorPicker investors={names} value={selected} onSelect={setSelected} />
        {!selected && (
          <p className="mt-4 text-sm text-text-secondary">
            Select an investor to preview their statement, compose a personalized email, and render a custom PDF.
          </p>
        )}
      </Card>

      {selected && (
        <>
          <ReportPreview investorName={selected} />
          <InvestorCompose investorName={selected} />
        </>
      )}
    </div>
  );
}
