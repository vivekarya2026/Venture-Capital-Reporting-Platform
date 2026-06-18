import { useEffect, useRef, useState } from "react";
import { useAppState } from "../lib/appState";
import { useToast } from "../lib/toast";
import { draftEmail, narrate, renderPdf, sendOneEmail } from "../lib/api";
import { Card } from "./Card";
import { Button } from "./Button";
import { PdfPreview } from "./PdfPreview";

// Per-investor compose: AI-drafted (and editable) email + report narrative.
// Send the email (SMTP) and render a custom PDF with the edited narrative.
export function InvestorCompose({ investorName }: { investorName: string }) {
  const { getRef, quarterLabel } = useAppState();
  const toast = useToast();

  const [to, setTo] = useState("");
  const [subject, setSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [draftingEmail, setDraftingEmail] = useState(false);
  const [sending, setSending] = useState(false);

  const [narrative, setNarrative] = useState("");
  const [draftingNarr, setDraftingNarr] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const pdfUrlRef = useRef<string | null>(null);

  // reset when the selected investor changes
  useEffect(() => {
    setTo("");
    setSubject("");
    setEmailBody("");
    setNarrative("");
    if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
    pdfUrlRef.current = null;
    setPdfUrl(null);
  }, [investorName]);

  useEffect(() => () => { if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current); }, []);

  async function draftEmailWithAI() {
    const ref = getRef();
    if (!ref) return;
    setDraftingEmail(true);
    try {
      const res = await draftEmail(ref, investorName);
      setSubject(res.subject);
      setEmailBody(res.body);
      if (res.ai_skipped) toast.error("AI unavailable — used a deterministic draft.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Draft failed.");
    } finally {
      setDraftingEmail(false);
    }
  }

  async function send() {
    const ref = getRef();
    if (!ref) return;
    setSending(true);
    try {
      await sendOneEmail({
        ref, investorName, toEmail: to.trim(), subject, body: emailBody,
        quarterLabel, narrativeOverride: narrative || undefined,
      });
      toast.success(`Sent to ${to.trim()}.`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Send failed.");
    } finally {
      setSending(false);
    }
  }

  async function copyEmail() {
    await navigator.clipboard?.writeText(`Subject: ${subject}\n\n${emailBody}`);
    toast.success("Email copied to clipboard.");
  }

  async function draftNarrativeWithAI() {
    const ref = getRef();
    if (!ref) return;
    setDraftingNarr(true);
    try {
      const res = await narrate(ref, "investor", investorName);
      setNarrative(res.narrative);
      if (res.ai_skipped) toast.error("AI unavailable — used a deterministic summary.");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Draft failed.");
    } finally {
      setDraftingNarr(false);
    }
  }

  async function renderCustom() {
    const ref = getRef();
    if (!ref || !narrative.trim()) return;
    setRendering(true);
    try {
      const blob = await renderPdf(ref, investorName, undefined, narrative);
      if (pdfUrlRef.current) URL.revokeObjectURL(pdfUrlRef.current);
      const url = URL.createObjectURL(blob);
      pdfUrlRef.current = url;
      setPdfUrl(url);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Render failed.");
    } finally {
      setRendering(false);
    }
  }

  const inputCls =
    "min-h-[44px] w-full rounded-control border border-border bg-surface-2 px-3 text-sm text-text placeholder:text-text-secondary";

  return (
    <div className="space-y-4">
      {/* Email composer */}
      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="label-text">Personalized email</h3>
          <Button variant="secondary" onClick={draftEmailWithAI} loading={draftingEmail}>
            Draft with AI
          </Button>
        </div>
        <div className="space-y-3">
          <label className="block">
            <span className="label-text mb-1 block">To</span>
            <input
              type="email"
              value={to}
              onChange={(e) => setTo(e.target.value)}
              placeholder="investor@example.com"
              className={inputCls}
            />
            <span className="mt-1 block text-xs text-text-secondary">
              The workbook has no email column — enter the recipient. Sending requires SMTP configured in Settings.
            </span>
          </label>
          <label className="block">
            <span className="label-text mb-1 block">Subject</span>
            <input value={subject} onChange={(e) => setSubject(e.target.value)} className={inputCls} />
          </label>
          <label className="block">
            <span className="label-text mb-1 block">Body</span>
            <textarea
              value={emailBody}
              onChange={(e) => setEmailBody(e.target.value)}
              rows={7}
              placeholder="Write the email, or click “Draft with AI”."
              className="w-full rounded-control border border-border bg-surface-2 px-3 py-2 text-sm text-text placeholder:text-text-secondary"
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <Button onClick={send} loading={sending} disabled={!to.trim() || !subject.trim() || !emailBody.trim()}>
              Send email
            </Button>
            <Button variant="secondary" onClick={copyEmail} disabled={!subject && !emailBody}>
              Copy
            </Button>
          </div>
        </div>
      </Card>

      {/* Custom report narrative */}
      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="label-text">Custom report narrative</h3>
          <Button variant="secondary" onClick={draftNarrativeWithAI} loading={draftingNarr}>
            Draft with AI
          </Button>
        </div>
        <textarea
          value={narrative}
          onChange={(e) => setNarrative(e.target.value)}
          rows={5}
          placeholder="Write the report's summary narrative, or click “Draft with AI”. It replaces the auto summary in the PDF."
          className="w-full rounded-control border border-border bg-surface-2 px-3 py-2 text-sm text-text placeholder:text-text-secondary"
        />
        <div className="mt-3">
          <Button onClick={renderCustom} loading={rendering} disabled={!narrative.trim()}>
            Render custom PDF
          </Button>
        </div>
        <div className="mt-4">
          <PdfPreview url={pdfUrl} title={`Custom statement — ${investorName}`} />
        </div>
      </Card>
    </div>
  );
}
