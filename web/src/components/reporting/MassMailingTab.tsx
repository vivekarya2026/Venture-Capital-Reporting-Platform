import { useCallback, useEffect, useRef, useState } from "react";
import { useAppState } from "../../lib/appState";
import { useToast } from "../../lib/toast";
import {
  batchDownload,
  batchStart,
  batchStatus,
  emailPreview,
  emailRetry,
  emailSend,
  emailStatus,
} from "../../lib/api";
import type { BatchStatus, EmailJobStatus, EmailPreviewResponse } from "../../lib/types";
import { downloadBlob } from "../../lib/download";
import { Card } from "../Card";
import { Button } from "../Button";
import { Badge } from "../Badge";
import { Spinner } from "../Spinner";
import { BatchProgress } from "../BatchProgress";
import { EmailSendList } from "../EmailSendList";
import { UploadDropzone } from "../UploadDropzone";
import { FocusTrapDialog } from "../FocusTrapDialog";

// Mass mailing = generate all statements (step 1) then email them (step 2).
export function MassMailingTab() {
  const { getRef, quarterLabel, asOfDate } = useAppState();
  const toast = useToast();

  // ---- Step 1: batch generation ----
  const [includeNarratives, setIncludeNarratives] = useState(true);
  const [batchJobId, setBatchJobId] = useState<string | null>(null);
  const [batch, setBatch] = useState<BatchStatus | null>(null);
  const [batchStarting, setBatchStarting] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const batchTimer = useRef<number | null>(null);

  // ---- Step 2: email ----
  const [emailFile, setEmailFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<EmailPreviewResponse | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [emailJobId, setEmailJobId] = useState<string | null>(null);
  const [emailJob, setEmailJob] = useState<EmailJobStatus | null>(null);
  const [emailSending, setEmailSending] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const emailTimer = useRef<number | null>(null);

  const pollBatch = useCallback((jobId: string) => {
    const tick = async () => {
      try {
        const s = await batchStatus(jobId);
        setBatch(s);
        if (s.status === "done" || s.status === "failed") {
          if (batchTimer.current) window.clearTimeout(batchTimer.current);
          return;
        }
      } catch {
        /* keep polling */
      }
      batchTimer.current = window.setTimeout(tick, 1200);
    };
    tick();
  }, []);

  const pollEmail = useCallback((jobId: string) => {
    const tick = async () => {
      try {
        const s = await emailStatus(jobId);
        setEmailJob(s);
        if (s.status === "done" || s.status === "failed") {
          if (emailTimer.current) window.clearTimeout(emailTimer.current);
          return;
        }
      } catch {
        /* keep polling */
      }
      emailTimer.current = window.setTimeout(tick, 1200);
    };
    tick();
  }, []);

  useEffect(() => {
    return () => {
      if (batchTimer.current) window.clearTimeout(batchTimer.current);
      if (emailTimer.current) window.clearTimeout(emailTimer.current);
    };
  }, []);

  async function startBatch() {
    const ref = getRef();
    if (!ref) return;
    setBatchStarting(true);
    setBatch(null);
    try {
      const { job_id } = await batchStart(ref, quarterLabel, includeNarratives, asOfDate);
      setBatchJobId(job_id);
      pollBatch(job_id);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to start batch.");
    } finally {
      setBatchStarting(false);
    }
  }

  async function download() {
    if (!batchJobId) return;
    setDownloading(true);
    try {
      const blob = await batchDownload(batchJobId);
      downloadBlob(blob, `${quarterLabel.replace(/\s+/g, "_")}_statements.zip`);
      toast.success("Download started.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Download failed.");
    } finally {
      setDownloading(false);
    }
  }

  async function runPreview(f: File) {
    const ref = getRef();
    if (!ref) return;
    setPreviewBusy(true);
    setPreview(null);
    setEmailJob(null);
    setEmailJobId(null);
    try {
      const res = await emailPreview(f, quarterLabel, ref.workbook_path);
      setPreview(res);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Email preview failed.");
    } finally {
      setPreviewBusy(false);
    }
  }

  async function confirmSend() {
    setConfirmOpen(false);
    if (!preview) return;
    const deliveries = preview.matches
      .filter((m) => m.email && m.pdf_exists)
      .map((m) => ({ investor_name: m.investor_name, email: m.email, pdf_path: m.pdf_path }));
    setEmailSending(true);
    try {
      const { job_id } = await emailSend(quarterLabel, deliveries);
      setEmailJobId(job_id);
      pollEmail(job_id);
      toast.success(`Queued ${deliveries.length} email${deliveries.length === 1 ? "" : "s"}.`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Send failed.");
    } finally {
      setEmailSending(false);
    }
  }

  async function retryFailed() {
    if (!emailJobId) return;
    setRetrying(true);
    try {
      await emailRetry(emailJobId);
      pollEmail(emailJobId);
      toast.success("Retrying failed deliveries.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Retry failed.");
    } finally {
      setRetrying(false);
    }
  }

  const batchDone = batch?.status === "done";
  const sendCount = preview?.send_count ?? 0;
  const missingCount = preview?.missing_count ?? 0;
  const totalCount = (preview?.matches.length ?? 0) + (preview?.no_email.length ?? 0);

  return (
    <div className="space-y-6">
      {/* Step 1 — generate all statements */}
      <Card>
        <h2 className="label-text mb-3">Step 1 · Generate all statements</h2>
        <p className="mb-3 text-sm text-text-secondary">
          Produce every investor statement (and the syndicate report) for {quarterLabel}, bundled
          as a zip. Required before emailing.
        </p>
        <label className="mb-4 flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={includeNarratives}
            onChange={(e) => setIncludeNarratives(e.target.checked)}
            className="h-4 w-4 accent-[color:var(--color-accent)]"
          />
          Include AI narratives
        </label>

        {!batch && (
          <Button size="lg" onClick={startBatch} loading={batchStarting}>
            Generate all
          </Button>
        )}

        {batch && !batchDone && (
          <div className="space-y-3">
            <BatchProgress status={batch} />
            <p className="flex items-center gap-2 text-sm text-text-secondary">
              <Spinner size={16} /> Generating…
            </p>
          </div>
        )}

        {batch && batchDone && (
          <div className="space-y-4">
            <BatchProgress status={batch} />
            <div className="reveal-on-mount rounded-card border border-accent/40 bg-accent/10 p-4">
              <p className="font-display text-lg text-success-text">
                ✓ Done — {batch.completed} statement{batch.completed === 1 ? "" : "s"} generated.
              </p>
              {batch.ai_skipped && (
                <p className="mt-1 text-xs text-text-secondary">
                  Some narratives were skipped (AI unavailable).
                </p>
              )}
              <div className="mt-3">
                <Button onClick={download} loading={downloading} disabled={!batch.zip_ready}>
                  Download zip
                </Button>
              </div>
            </div>
            {batch.failures.length > 0 && (
              <div className="rounded-card border border-error/40 bg-error/10 p-3">
                <h3 className="mb-2 font-semibold text-error">
                  {batch.failures.length} failure{batch.failures.length === 1 ? "" : "s"}
                </h3>
                <ul className="space-y-1 text-sm">
                  {batch.failures.map((f, i) => (
                    <li key={i}>
                      <span className="font-mono">{f.report}</span>: {f.error}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Step 2 — email delivery */}
      <Card>
        <h2 className="label-text mb-3">Step 2 · Send by email</h2>
        <p className="mb-3 text-sm text-text-secondary">
          Upload the email roster (.xlsx) to match investors to addresses and the generated PDFs.
          {!batchDone && " Generate the statements above first, or PDFs may be missing."}
        </p>
        <UploadDropzone
          fileName={emailFile?.name}
          disabled={previewBusy}
          onFile={(f) => {
            setEmailFile(f);
            runPreview(f);
          }}
        />
        {previewBusy && (
          <p className="mt-3 flex items-center gap-2 text-sm text-text-secondary">
            <Spinner size={16} /> Matching investors…
          </p>
        )}

        {preview && (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <Badge tone="accent">
                Send to {sendCount} of {totalCount}
              </Badge>
              {missingCount > 0 && <Badge tone="warn">{missingCount} missing email</Badge>}
            </div>
            <EmailSendList matches={preview.matches} noEmail={preview.no_email} />
            <Button
              onClick={() => setConfirmOpen(true)}
              loading={emailSending}
              disabled={sendCount === 0 || !!emailJobId}
            >
              Send emails
            </Button>
          </div>
        )}

        {emailJob && (
          <div className="mt-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm">
                <span className="text-success-text">{emailJob.sent} sent</span>
                {emailJob.failed > 0 && (
                  <span className="ml-2 text-error">{emailJob.failed} failed</span>
                )}
                <span className="ml-2 text-text-secondary">of {emailJob.total}</span>
              </p>
              <Badge tone={emailJob.status === "failed" ? "error" : "neutral"}>
                {emailJob.status}
              </Badge>
            </div>
            <div className="overflow-x-auto rounded-card border border-border bg-surface-2">
              <table className="w-full text-sm">
                <caption className="sr-only">Email delivery results</caption>
                <thead>
                  <tr className="label-text text-text-secondary">
                    <th scope="col" className="p-2 text-left">Investor</th>
                    <th scope="col" className="p-2 text-left">Email</th>
                    <th scope="col" className="p-2 text-left">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {emailJob.results.map((r, i) => (
                    <tr key={`${r.investor_name}-${i}`} className="border-t border-border">
                      <th scope="row" className="p-2 text-left font-normal">{r.investor_name}</th>
                      <td className="p-2">{r.email}</td>
                      <td className="p-2">
                        {r.status === "sent" ? (
                          <Badge tone="success">sent</Badge>
                        ) : (
                          <Badge tone="error">{r.error || "failed"}</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {emailJob.failed > 0 && (emailJob.status === "done" || emailJob.status === "failed") && (
              <Button variant="secondary" onClick={retryFailed} loading={retrying}>
                Retry failed
              </Button>
            )}
          </div>
        )}
      </Card>

      <FocusTrapDialog
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Confirm email send"
        description={`This will email ${sendCount} of ${totalCount} investors${
          missingCount > 0 ? ` (${missingCount} excluded — missing email)` : ""
        } for ${quarterLabel}. This cannot be undone.`}
      >
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirmOpen(false)}>
            Cancel
          </Button>
          <Button onClick={confirmSend}>Send to {sendCount}</Button>
        </div>
      </FocusTrapDialog>
    </div>
  );
}
