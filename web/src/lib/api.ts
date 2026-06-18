import type {
  BatchStartResponse,
  BatchStatus,
  ChatResponse,
  ComputeResponse,
  ConfirmResponse,
  EmailDraftResponse,
  EmailJobStatus,
  EmailPreviewResponse,
  EmailSendResponse,
  EmailDelivery,
  ExplainResponse,
  Flag,
  IngestResponse,
  InvestorDetail,
  LlmSettings,
  LlmTestResponse,
  NarrateResponse,
  ReconcileResponse,
  ReportBuilderResponse,
  ResearchResponse,
  TavilyTestResponse,
  WorkbookRef,
} from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

// Operator auth was removed; requests carry no Authorization header.
function authHeaders(extra?: Record<string, string>): Record<string, string> {
  return { ...(extra ?? {}) };
}

async function parseError(res: Response): Promise<never> {
  let detail = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    detail = body.detail ?? body.error ?? body.message ?? detail;
    if (typeof detail !== "string") detail = JSON.stringify(detail);
  } catch {
    /* non-JSON body */
  }
  throw new ApiError(detail, res.status);
}

async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<T>;
}

async function jsonGet<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: authHeaders() });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<T>;
}

async function blobPost(path: string, body: unknown): Promise<Blob> {
  const res = await fetch(path, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.blob();
}

async function blobGet(path: string): Promise<Blob> {
  const res = await fetch(path, { headers: authHeaders() });
  if (!res.ok) return parseError(res);
  return res.blob();
}

// ---- Ingest / mapping ----

export async function ingest(
  upload: File,
  quarterLabel: string,
  asOfDate: string,
): Promise<IngestResponse> {
  const form = new FormData();
  form.append("upload", upload);
  form.append("quarter_label", quarterLabel);
  form.append("as_of_date", asOfDate);
  const res = await fetch("/operator/ingest", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<IngestResponse>;
}

export function ingestConfirm(ref: WorkbookRef): Promise<ConfirmResponse> {
  return jsonPost<ConfirmResponse>("/operator/ingest/confirm", ref);
}

// ---- Compute / reconcile ----

export function compute(ref: WorkbookRef): Promise<ComputeResponse> {
  return jsonPost<ComputeResponse>("/operator/compute", ref);
}

export function reconcile(ref: WorkbookRef): Promise<ReconcileResponse> {
  return jsonPost<ReconcileResponse>("/operator/reconcile", ref);
}

export function reconcileExplain(flag: Flag): Promise<ExplainResponse> {
  return jsonPost<ExplainResponse>("/operator/reconcile/explain", { flag });
}

// ---- Investor ----

export function investor(
  ref: WorkbookRef,
  investorName: string,
): Promise<InvestorDetail> {
  return jsonPost<InvestorDetail>("/operator/investor", {
    ...ref,
    investor_name: investorName,
  });
}

// ---- AI: narrate / chat / report-builder ----

export function narrate(
  ref: WorkbookRef,
  scope: "investor" | "syndicate",
  investorName?: string,
): Promise<NarrateResponse> {
  return jsonPost<NarrateResponse>("/operator/narrate", {
    ...ref,
    scope,
    investor_name: investorName,
  });
}

export function chat(
  ref: WorkbookRef,
  question: string,
  scope: "portfolio" | "investor",
  investorName?: string,
  useWeb?: boolean,
): Promise<ChatResponse> {
  return jsonPost<ChatResponse>("/operator/chat", {
    ...ref,
    question,
    scope,
    investor_name: investorName,
    ...(useWeb ? { use_web: true } : {}),
  });
}

// ---- Research (web-grounded) ----

export function research(question: string, maxResults = 5): Promise<ResearchResponse> {
  return jsonPost<ResearchResponse>("/operator/research", {
    question,
    max_results: maxResults,
  });
}

// ---- Personalized email: AI draft + single custom send ----

export function draftEmail(ref: WorkbookRef, investorName: string): Promise<EmailDraftResponse> {
  return jsonPost<EmailDraftResponse>("/operator/draft-email", {
    ...ref,
    scope: "investor",
    investor_name: investorName,
  });
}

export function sendOneEmail(payload: {
  ref: WorkbookRef;
  investorName: string;
  toEmail: string;
  subject: string;
  body: string;
  quarterLabel: string;
  narrativeOverride?: string;
}): Promise<{ status: string; to: string; investor: string }> {
  return jsonPost("/operator/email/send-one", {
    ...payload.ref,
    investor_name: payload.investorName,
    to_email: payload.toEmail,
    subject: payload.subject,
    body: payload.body,
    quarter_label: payload.quarterLabel,
    ...(payload.narrativeOverride ? { narrative_override: payload.narrativeOverride } : {}),
  });
}

export function reportBuilder(
  ref: WorkbookRef,
  request: string,
): Promise<ReportBuilderResponse> {
  return jsonPost<ReportBuilderResponse>("/operator/report-builder", {
    ...ref,
    request,
  });
}

// ---- Render PDFs ----

export function renderPdf(
  ref: WorkbookRef,
  investorName: string,
  scope?: "no_narrative",
  narrativeOverride?: string,
): Promise<Blob> {
  return blobPost("/operator/render", {
    ...ref,
    investor_name: investorName,
    ...(scope ? { scope } : {}),
    ...(narrativeOverride ? { narrative_override: narrativeOverride } : {}),
  });
}

export function renderSyndicate(
  ref: WorkbookRef,
  quarterLabel: string,
  scope?: "no_narrative",
): Promise<Blob> {
  return blobPost("/operator/render/syndicate", {
    ...ref,
    quarter_label: quarterLabel,
    ...(scope ? { scope } : {}),
  });
}

// ---- Batch ----

export function batchStart(
  ref: WorkbookRef,
  quarterLabel: string,
  includeNarratives: boolean,
  asOfDate?: string,
): Promise<BatchStartResponse> {
  return jsonPost<BatchStartResponse>("/operator/batch", {
    ...ref,
    quarter_label: quarterLabel,
    as_of_date: asOfDate,
    include_narratives: includeNarratives,
  });
}

export function batchStatus(jobId: string): Promise<BatchStatus> {
  return jsonGet<BatchStatus>(`/operator/batch/${encodeURIComponent(jobId)}`);
}

export function batchDownload(jobId: string): Promise<Blob> {
  return blobGet(`/operator/batch/${encodeURIComponent(jobId)}/download`);
}

// ---- Settings ----

export function getLlmSettings(): Promise<LlmSettings> {
  return jsonGet<LlmSettings>("/operator/settings/llm");
}

export function putLlmSettings(payload: {
  provider: string;
  base_url: string;
  model: string;
  api_key?: string;
  tavily_api_key?: string;
}): Promise<LlmSettings> {
  const res = fetch("/operator/settings/llm", {
    method: "PUT",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  }).then(async (r) => (r.ok ? r.json() : parseError(r)));
  return res as Promise<LlmSettings>;
}

export function testLlmSettings(payload: {
  provider: string;
  base_url: string;
  model: string;
  api_key?: string;
}): Promise<LlmTestResponse> {
  return jsonPost<LlmTestResponse>("/operator/settings/llm/test", payload);
}

export function testTavily(apiKey?: string): Promise<TavilyTestResponse> {
  return jsonPost<TavilyTestResponse>("/operator/settings/tavily/test", {
    ...(apiKey ? { api_key: apiKey } : {}),
  });
}

// ---- Email ----

export async function emailPreview(
  upload: File,
  quarterLabel: string,
  workbookPath: string,
): Promise<EmailPreviewResponse> {
  const form = new FormData();
  form.append("upload", upload);
  form.append("quarter_label", quarterLabel);
  form.append("workbook_path", workbookPath);
  const res = await fetch("/operator/email/preview", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) return parseError(res);
  return res.json() as Promise<EmailPreviewResponse>;
}

export function emailSend(
  quarterLabel: string,
  deliveries: EmailDelivery[],
): Promise<EmailSendResponse> {
  return jsonPost<EmailSendResponse>("/operator/email/send", {
    quarter_label: quarterLabel,
    deliveries,
  });
}

export function emailStatus(jobId: string): Promise<EmailJobStatus> {
  return jsonGet<EmailJobStatus>(`/operator/email/${encodeURIComponent(jobId)}`);
}

export function emailRetry(jobId: string): Promise<{ job_id: string; retrying: number }> {
  return jsonPost(`/operator/email/${encodeURIComponent(jobId)}/retry`, {});
}

// ---- Health ----

export async function health(): Promise<boolean> {
  try {
    const res = await fetch("/health");
    return res.ok;
  } catch {
    return false;
  }
}
