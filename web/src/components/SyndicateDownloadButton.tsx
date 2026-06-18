import { useState } from "react";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { renderSyndicate } from "../lib/api";
import { downloadBlob } from "../lib/download";
import { Button } from "./Button";

interface Props {
  size?: "md" | "lg";
  label?: string;
}

// Regenerates and downloads the fund-level syndicate report for the loaded
// quarter. Disabled until a workbook is loaded. The narrative is included; if no
// LLM is reachable the backend falls back to a deterministic summary, so the
// download always succeeds.
export function SyndicateDownloadButton({ size = "md", label = "Download syndicate report" }: Props) {
  const { getRef, quarterLabel, dataReady } = useAppState();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  async function run() {
    const ref = getRef();
    if (!ref) return;
    setBusy(true);
    try {
      const blob = await renderSyndicate(ref, quarterLabel);
      downloadBlob(blob, `${quarterLabel.replace(/\s+/g, "_")}_syndicate.pdf`);
      toast.success("Syndicate report downloaded.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Syndicate render failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Button variant="secondary" size={size} onClick={run} loading={busy} disabled={!dataReady}>
      {label}
    </Button>
  );
}
