import { useState } from "react";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { renderPdf, renderSyndicate } from "../lib/api";
import { downloadBlob } from "../lib/download";
import { Button } from "./Button";

// Compact icon + "PDF" export button used on the Dashboard for BOTH modes:
// syndicate → the fund report; investor → the selected investor's statement.
export function ExportPdfButton({
  mode,
  investorName,
}: {
  mode: "syndicate" | "investor";
  investorName?: string | null;
}) {
  const { getRef, quarterLabel, dataReady } = useAppState();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  const disabled = !dataReady || (mode === "investor" && !investorName);
  const title =
    mode === "syndicate"
      ? "Download syndicate report (PDF)"
      : investorName
        ? `Download ${investorName} statement (PDF)`
        : "Select an investor to export their PDF";

  async function run() {
    const ref = getRef();
    if (!ref) return;
    setBusy(true);
    try {
      const q = quarterLabel.replace(/\s+/g, "_");
      if (mode === "syndicate") {
        downloadBlob(await renderSyndicate(ref, quarterLabel), `${q}_syndicate.pdf`);
      } else {
        const name = investorName!;
        downloadBlob(await renderPdf(ref, name), `${name.replace(/\s+/g, "_")}_${q}.pdf`);
      }
      toast.success("PDF downloaded.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Export failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Button
      variant="secondary"
      onClick={run}
      loading={busy}
      disabled={disabled}
      title={title}
      aria-label={title}
      className="px-3"
    >
      {!busy && <PdfIcon />}
      PDF
    </Button>
  );
}

function PdfIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true" className="shrink-0">
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5z"
            stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M14 3v5h5" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M12 11v5m0 0 2-2m-2 2-2-2"
            stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
