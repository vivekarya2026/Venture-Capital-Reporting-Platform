import { useEffect, useRef, useState } from "react";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { batchDownload, batchStart, batchStatus } from "../lib/api";
import { downloadBlob } from "../lib/download";
import { Button } from "./Button";

// One-click mass-export: runs the batch (all investor PDFs + syndicate), polls,
// and downloads the zip when ready. Reuses the existing batch pipeline.
export function ExportAllButton() {
  const { getRef, quarterLabel, asOfDate, dataReady } = useAppState();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const timer = useRef<number | null>(null);

  useEffect(() => () => { if (timer.current) window.clearTimeout(timer.current); }, []);

  async function run() {
    const ref = getRef();
    if (!ref) return;
    setBusy(true);
    setProgress("Starting…");
    try {
      const { job_id } = await batchStart(ref, quarterLabel, true, asOfDate);
      const poll = async () => {
        try {
          const s = await batchStatus(job_id);
          setProgress(`Generating… ${s.completed}/${s.total || "?"}`);
          if (s.status === "done" || s.status === "failed") {
            if (timer.current) window.clearTimeout(timer.current);
            if (s.zip_ready) {
              const blob = await batchDownload(job_id);
              downloadBlob(blob, `${quarterLabel.replace(/\s+/g, "_")}_statements.zip`);
              toast.success("Exported all investor statements.");
            } else {
              toast.error("Export finished but no zip was produced.");
            }
            setBusy(false);
            setProgress(null);
            return;
          }
        } catch {
          /* keep polling through transient errors */
        }
        timer.current = window.setTimeout(poll, 1200);
      };
      poll();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Export failed.");
      setBusy(false);
      setProgress(null);
    }
  }

  return (
    <Button variant="secondary" onClick={run} loading={busy} disabled={!dataReady}>
      {progress ?? "Export all statements (.zip)"}
    </Button>
  );
}
