// ---- API contract types (mirror the FastAPI operator API) ----

export interface WorkbookRef {
  workbook_path: string;
  deal_columns?: Record<string, number>;
  investor_columns?: Record<string, number>;
  deal_header_row?: number;
  investor_header_row?: number;
  residual_convention: string;
}

export interface ReviewFlag {
  sheet: string;
  row: number;
  field: string;
  raw: string;
  message: string;
}

export interface MappingProposal {
  sheet: string;
  header_row_index: number;
  required_fields: string[];
  columns: [number, string][];
  proposed: Record<string, number>;
  confidence: Record<string, number>;
  unmapped: string[];
}

export interface IngestCounts {
  companies: number;
  investors: number;
  commitments: number;
}

export interface IngestResponse {
  status: "ready" | "needs_confirmation" | "unmappable";
  workbook_path: string;
  quarter_label: string;
  as_of_date: string;
  counts?: IngestCounts;
  review_flags?: ReviewFlag[];
  proposals?: MappingProposal[];
  error?: string;
}

export interface ConfirmResponse {
  status: "ready";
  counts: IngestCounts;
  review_flags: ReviewFlag[];
}

export interface Slice {
  label: string;
  amount: number;
  pct: number;
  count: number;
}

export interface Deal {
  company: string;
  spv_code: string;
  stage: string;
  industry: string;
  status: string;
  total_invested: number;
  residual_value: number;
  distributions: number;
  irr_computed: number;
  moic_computed: number;
  irr_provided: number | null;
  moic_provided: number | null;
}

export interface InvestorSummary {
  name: string;
  email: string;
  is_active: boolean;
  entity_type: string;
  paid_in: number;
  current_value: number;
  distributions: number;
  irr: number;
  moic: number;
  n_positions: number;
}

export interface CashflowPoint {
  year: number;
  net: number;
  cumulative: number;
}

export interface Portfolio {
  total_invested: number;
  total_current_value: number;
  total_distributions: number;
  gross_irr: number;
  gross_moic: number;
  dpi: number;
  allocation_by_industry: Slice[];
  allocation_by_stage: Slice[];
  deals: Deal[];
  cashflow_timeline?: CashflowPoint[];
}

export interface ComputeResponse {
  portfolio: Portfolio;
  investors: InvestorSummary[];
  counts: IngestCounts;
  reconciliation: { all_clear: boolean; n_flags: number };
  review_flags: ReviewFlag[];
  residual_convention: string;
}

export interface Flag {
  deal: string;
  check: string;
  our_value: number;
  provided_value: number;
  gap: number;
  gap_pct: number;
  severity: "info" | "warn";
  message: string;
  stage: string;
  industry: string;
  status: string;
}

export interface ReconcileResponse {
  all_clear: boolean;
  checked: number;
  skipped: string[];
  flags: Flag[];
}

export interface ExplainResponse {
  explanation: string;
  ai_skipped: boolean;
  ai_skip_reason?: string;
}

export interface Position {
  company: string;
  stage: string;
  industry: string;
  commitment: number;
  share: number;
  current_value: number;
  distributions: number;
  deal_fee: number;
  moic: number;
}

export interface InvestorDetail extends InvestorSummary {
  positions: Position[];
  allocation_by_industry: Slice[];
  allocation_by_stage: Slice[];
  cashflow_timeline?: CashflowPoint[];
}

export interface ResearchSource {
  title: string;
  url: string;
}

export interface NarrateResponse {
  narrative: string;
  ai_skipped: boolean;
  ai_skip_reason?: string;
  sources?: ResearchSource[];
  web_used?: boolean;
}

export interface ChatResponse {
  answer: string;
  grounded: boolean;
  ai_skipped: boolean;
  ai_skip_reason?: string;
  sources?: ResearchSource[];
  web_used?: boolean;
}

export interface ResearchResponse {
  answer: string;
  sources: ResearchSource[];
  web_used: boolean;
  ai_skipped: boolean;
  ai_skip_reason?: string;
}

export interface EmailDraftResponse {
  subject: string;
  body: string;
  ai_skipped: boolean;
  ai_skip_reason?: string;
}

export interface ReportBuilderResponse {
  filters: Record<string, unknown>;
  clarifying_question: string | null;
  available_filters: {
    industry: string[];
    stage: string[];
    status: string[];
  };
  ai_skipped?: boolean;
  note?: string;
}

export interface BatchStartResponse {
  job_id: string;
}

export interface BatchStatus {
  status: "queued" | "running" | "done" | "failed";
  total: number;
  completed: number;
  failed_count: number;
  failures: { report: string; error: string }[];
  ai_skipped: boolean;
  zip_ready: boolean;
}

export interface LlmSettings {
  provider: string;
  base_url: string;
  model: string;
  key_set: boolean;
  tavily_key_set?: boolean;
  source: string;
}

export interface LlmTestResponse {
  ok: boolean;
  model_name?: string;
  reason?: string;
  detail?: string;
}

export interface TavilyTestResponse {
  ok: boolean;
  reason?: string;
  detail?: string;
}

export interface EmailMatch {
  investor_name: string;
  email: string;
  pdf_path: string;
  pdf_exists: boolean;
  status: string;
}

export interface EmailPreviewResponse {
  matches: EmailMatch[];
  no_email: EmailMatch[];
  send_count: number;
  missing_count: number;
}

export interface EmailDelivery {
  investor_name: string;
  email: string;
  pdf_path: string;
}

export interface EmailSendResponse {
  job_id: string;
  queued: number;
}

export interface EmailJobStatus {
  status: string;
  total: number;
  sent: number;
  failed: number;
  results: {
    investor_name: string;
    email: string;
    status: string;
    error?: string;
  }[];
}
