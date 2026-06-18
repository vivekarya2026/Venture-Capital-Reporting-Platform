import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { ingest, ingestConfirm } from "../lib/api";
import type { IngestResponse, MappingProposal, ReviewFlag } from "../lib/types";
import { Card } from "../components/Card";
import { Button } from "../components/Button";
import { UploadDropzone } from "../components/UploadDropzone";
import { DataSummary } from "../components/DataSummary";
import { MappingConfirm, type ConfirmedMapping } from "../components/MappingConfirm";
import { Spinner } from "../components/Spinner";

export function DataScreen() {
  const navigate = useNavigate();
  const toast = useToast();
  const {
    quarterLabel,
    asOfDate,
    setQuarterLabel,
    setAsOfDate,
    setLoaded,
    dataReady,
    counts,
  } = useAppState();

  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unmappableError, setUnmappableError] = useState<string | null>(null);
  const [proposals, setProposals] = useState<MappingProposal[] | null>(null);
  const [reviewFlags, setReviewFlags] = useState<ReviewFlag[]>([]);
  const [pendingWorkbookPath, setPendingWorkbookPath] = useState<string | null>(null);

  function resetResults() {
    setProposals(null);
    setUnmappableError(null);
    setError(null);
  }

  async function doIngest(f: File) {
    setBusy(true);
    resetResults();
    setReviewFlags([]);
    try {
      const res: IngestResponse = await ingest(f, quarterLabel.trim(), asOfDate.trim());
      setPendingWorkbookPath(res.workbook_path);
      if (res.status === "ready" && res.counts) {
        setReviewFlags(res.review_flags ?? []);
        setLoaded({ workbookPath: res.workbook_path, counts: res.counts });
        toast.success("Workbook loaded.");
      } else if (res.status === "needs_confirmation") {
        setProposals(res.proposals ?? []);
        setReviewFlags(res.review_flags ?? []);
      } else if (res.status === "unmappable") {
        setUnmappableError(res.error ?? "This workbook could not be mapped.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ingest failed.");
    } finally {
      setBusy(false);
    }
  }

  async function onConfirmMapping(mapping: ConfirmedMapping) {
    if (!pendingWorkbookPath) return;
    setConfirmBusy(true);
    setError(null);
    // Classify each sheet by its required fields, not by name: the investor
    // sheet has "investor_name"; the deal sheet has "total_invested". (Name
    // keywords are ambiguous — "IRR by Investment" contains "invest".)
    const invProp = proposals?.find((p) => p.required_fields.includes("investor_name"));
    const dealProp = proposals?.find((p) => p.required_fields.includes("total_invested"));
    const invSheet = invProp?.sheet;
    const dealSheet = dealProp?.sheet;
    const ref = {
      workbook_path: pendingWorkbookPath,
      residual_convention: "year_end",
      deal_columns: dealSheet ? mapping.bySheet[dealSheet] : undefined,
      investor_columns: invSheet ? mapping.bySheet[invSheet] : undefined,
      deal_header_row: dealSheet ? mapping.headerRows[dealSheet] : undefined,
      investor_header_row: invSheet ? mapping.headerRows[invSheet] : undefined,
    };
    try {
      const res = await ingestConfirm(ref);
      setReviewFlags(res.review_flags ?? []);
      setLoaded({
        workbookPath: pendingWorkbookPath,
        counts: res.counts,
        dealColumns: ref.deal_columns,
        investorColumns: ref.investor_columns,
        dealHeaderRow: ref.deal_header_row,
        investorHeaderRow: ref.investor_header_row,
      });
      setProposals(null);
      toast.success("Mapping confirmed and workbook loaded.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Confirmation failed.");
    } finally {
      setConfirmBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-display-md font-display">Data</h1>
        <p className="mt-1 text-text-secondary">
          Upload the quarter workbook. We validate and load it before you review.
        </p>
      </header>

      <Card>
        <h2 className="label-text mb-3">Quarter details</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="label-text mb-1 block">Quarter label</span>
            <input
              value={quarterLabel}
              onChange={(e) => setQuarterLabel(e.target.value)}
              placeholder="Q2 2026"
              className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text"
            />
          </label>
          <label className="block">
            <span className="label-text mb-1 block">As-of date</span>
            <input
              type="date"
              value={asOfDate}
              onChange={(e) => setAsOfDate(e.target.value)}
              className="min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text"
            />
          </label>
        </div>
      </Card>

      <Card>
        <h2 className="label-text mb-3">Workbook</h2>
        <UploadDropzone
          fileName={file?.name}
          disabled={busy}
          onFile={(f) => {
            setFile(f);
            doIngest(f);
          }}
        />
        {busy && (
          <div className="mt-3 flex items-center gap-2 text-sm text-text-secondary">
            <Spinner size={16} /> Validating workbook…
          </div>
        )}
      </Card>

      {unmappableError && (
        <Card>
          <div role="alert" className="rounded-card border border-error/40 bg-error/10 p-3">
            <h3 className="mb-1 font-semibold text-error">Could not map this workbook</h3>
            <p className="text-sm text-text">{unmappableError}</p>
            <p className="mt-2 text-sm text-text-secondary">
              Fix the workbook headers and upload again.
            </p>
          </div>
        </Card>
      )}

      {error && !proposals && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}

      {proposals && (
        <Card>
          <MappingConfirm
            proposals={proposals}
            onConfirm={onConfirmMapping}
            busy={confirmBusy}
            error={error}
          />
        </Card>
      )}

      {dataReady && counts && !proposals && (
        <Card>
          <DataSummary counts={counts} reviewFlags={reviewFlags} />
          <div className="mt-4 flex justify-end">
            <Button onClick={() => navigate("/reporting")}>Continue to Reporting →</Button>
          </div>
        </Card>
      )}
    </div>
  );
}
