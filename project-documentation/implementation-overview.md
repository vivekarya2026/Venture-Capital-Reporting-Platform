---
document_type: implementation-overview
version: "1.0.0"
status: current
created_by: product_manager
project: "k-street-capital-venture-reporting"
scope: MVP (ops generates and sends)
stack:
  engine: "Python 3.11 · openpyxl · numpy-financial · matplotlib · WeasyPrint · Jinja2"
  backend: "FastAPI · SQLAlchemy (async) · SQLite · Fernet · OpenAI/Anthropic SDKs · httpx (Tavily)"
  frontend: "React + Vite + TypeScript · Tailwind"
  ai: "Local LM Studio by default; swappable to OpenAI / Anthropic / Google; Tavily for web"
---

# Implementation Overview — K Street Capital Venture Reporting Platform

## Executive Summary

### Elevator pitch
Upload the syndicate's quarterly Excel workbook and the platform turns it into accurate, branded
investor and fund PDFs in minutes — with a local LLM writing the narrative and explaining any gaps,
running on one machine at near-zero cost.

### Problem
A venture syndicate (15 portfolio companies, 81 investors) produces quarterly performance reporting
by hand from a spreadsheet. It's slow, error-prone, and the numbers in the sheet aren't independently
verified. The operator needs **trustworthy, recomputed numbers** and **press-ready reports** without a
data team.

### What we built (the shape)
An **ops-first** tool: the operator uploads the workbook, reviews recomputed metrics and advisory
reconciliation flags, then generates and sends all reports. The financial math is **owned and
recomputed** (true XIRR, straight proration, MOIC) — never trusted from the sheet. AI writes words,
never numbers. It is **local-first** with zero outbound egress by default.

### Three pillars
- **Owned math** — the engine recomputes every figure; the LLM only narrates figures it is handed.
- **Local-first & private** — runs offline; LLM keys + SMTP password are encrypted at rest; web access
  (Tavily) is strictly opt-in.
- **Operator speed** — upload → dashboard → one-click PDFs / mass export / mass mail.

---

## Architecture

```
K Street/
├── engine/        Pure-Python numbers spine (no network; WeasyPrint isolated)
│   ├── workbook.py        Ingest: real-workbook contract, year-block detection, messy-value flags
│   ├── column_mapper.py   LLM-assisted column mapping when headers don't match
│   ├── calculator.py      True XIRR, straight proration, MOIC/DPI/RVPI/TVPI, allocations, J-curve
│   ├── validator.py       Advisory reconciliation (flags, never blocks)
│   ├── charts.py          matplotlib charts → PNG data-URIs (Inter font)
│   ├── renderer.py        WeasyPrint HTML→PDF (investor + syndicate); bundled Inter/JetBrains Mono
│   ├── brand.py           Brand tokens + chart palette + font base
│   └── templates/         Jinja2 PDF templates (base / investor / syndicate / _macros)
├── portal/        FastAPI service
│   ├── routes/ai.py       JSON API the SPA consumes (ingest…render…research…settings)
│   ├── llm/               Provider adapters + 6 features + Tavily client + fallbacks + crypto
│   ├── batch_service.py   Batch → render all → zip (durable BatchJob)
│   ├── report_email.py    SMTP delivery (custom subject/body)
│   └── models.py          SQLAlchemy ORM (LLMConfig, BatchJob, …)
├── web/           React + Vite + TS operator SPA (served at /app)
└── project-documentation/   PRD · design · architecture · this overview
```

**Data flow:** `.xlsx → workbook.load → calculator.compute → {validator.reconcile, charts, renderer}`
→ JSON to the SPA and/or PDF. The SPA holds the workbook path + confirmed mapping and passes them back
on each call (cheap recompute per request at this scale).

---

## Users

**Primary — Operations lead ("Maya").** Runs reporting each quarter. Medium technical comfort, lives in
the spreadsheet. Needs: load the workbook, trust the numbers, fix/explain discrepancies, generate and
send 81 investor statements + 1 fund report fast.

**Secondary — Investor (Scale layer, not MVP).** A magic-link self-serve portal exists in the codebase
(`/auth`, `/portal`) but is intentionally **not** the MVP path.

---

## Implemented features (MoSCoW, as delivered)

### MUST — shipped
| Feature | What it does |
|---|---|
| Workbook ingest | Two-sheet contract, alias column matching, year-block detection; messy multi-values (e.g. `Inactive_Dropped,Active`) are flagged, never crash. |
| LLM column mapping | If headers don't match, a local LLM proposes a mapping the operator confirms (`needs_confirmation`). |
| Owned metrics | True XIRR from dated yearly cash flows, straight proration (`commitment ÷ company total`), MOIC, DPI/RVPI/TVPI, allocations, cumulative cash-flow timeline. |
| Advisory reconciliation | Recomputed IRR/MOIC vs the sheet → `info`/`warn` flags with plain-English LLM explanation; never blocks. Residual convention `year_end` (default) / `as_of`. |
| Operator dashboard | **Syndicate ⇄ Investor** views: KPI hero, value bridge (TVPI = DPI + RVPI), J-curve, top holdings, **MOIC lollipop (log scale)**, allocation bars, realized-vs-unrealized, industry×stage concentration. |
| Reconciliation screen | Dedicated tab: banner + full flag list + per-flag "Why?" AI explanation. |
| Investor & syndicate PDFs | Branded, storytelling reports (Inter/JetBrains Mono, KPI hero, varied visuals, color-coded status). On-demand render + download. |
| Mass export | One action renders all investor PDFs + the fund report into a zip (durable batch job with progress). |
| Mass mailing | Upload an email roster → preview matches → confirm → SMTP send → retry failures. |
| Settings | LLM provider/base-url/model/key + Tavily key; "Test connection". Keys encrypted at rest, never returned. |

### SHOULD — shipped
| Feature | What it does |
|---|---|
| AI compose (per investor) | Draft a personalized **email** (subject+body) and the report **narrative** with AI; edit; **render a custom PDF** (narrative override) and **send** one custom email. |
| Portfolio Q&A chat | Grounded chat over the computed figures; optional web grounding (Tavily) toggle. |
| Research tool | Ad-hoc web research (Tavily) → synthesized, **cited** answer; degrades gracefully with no key. |
| Report builder | Plain-English → filter set (industry/stage/status) via the LLM. |
| Branding & type parity | K Street Capital wordmark in the SPA + PDF; PDF uses the same Inter + JetBrains Mono as the web app. |

### WON'T (this release) — explicitly out of scope
| Item | Why |
|---|---|
| Investor self-serve magic-link portal as MVP | Kept as a Scale-layer switch on the same spine, not the MVP path. |
| Management-fee / carry netting | Those columns don't exist in the real workbook; deal fee is disclosed, not netted. |
| Multi-vintage / multi-fund | Single 2022 vintage for the MVP. |

---

## Key user flow

```
┌────────┐   ┌───────────┐   ┌──────────────┐   ┌─────────────────────────────┐
│  DATA  │ → │ DASHBOARD │ → │ RECONCILE    │ → │ REPORTING                   │
│ upload │   │ syndicate │   │ review flags │   │ • Investor: preview+compose │
│ +map   │   │ /investor │   │ + AI "why?"  │   │ • Syndicate PDF             │
│ confirm│   │ KPIs+viz  │   │              │   │ • Mass export (zip)         │
└────────┘   └───────────┘   └──────────────┘   │ • Mass mailing (SMTP)       │
                                                 └─────────────────────────────┘
                Chat · Research available throughout · Settings for AI keys
```

1. **Data** — upload `.xlsx`; if headers don't match, confirm the LLM mapping; see counts + advisory flags.
2. **Dashboard** — fund overview (default) or a selected investor; export either as PDF (compact icon button).
3. **Reconciliation** — recomputed-vs-sheet flags with AI explanations.
4. **Reporting** — preview an investor, AI-compose their email + narrative, render a custom PDF, or
   mass-export / mass-mail everyone.

---

## Methodology (the owned math)
- **XIRR** recomputed from each company's dated yearly cash flows; residual value dated by the chosen
  convention (`year_end` default tends to read higher than the sheet's `as_of` dating — surfaced as an
  `info` flag, e.g. PCF-1 45.0% vs sheet 32.2%).
- **Proration** is straight: `commitment ÷ company total invested`, applied to residual value + cash flows.
- **MOIC** = (current value + distributions) ÷ invested; **DPI/RVPI/TVPI** at investor and fund level.
- The LLM **never** emits a figure that goes into a metric field; PDFs render numbers from the engine only.

---

## Security & privacy (as implemented)
- **Local-first, zero egress by default.** No outbound calls unless a Tavily key is set and the feature is
  explicitly opted into (chat "Use web", Research, narrate `use_web`).
- **Secrets at rest.** LLM API key and Tavily key are **Fernet-encrypted** in `LLMConfig`; never serialized
  to a response, log, or report (`key_set` / `tavily_key_set` booleans only). SMTP password lives in `.env`.
- **Email sending is SMTP-gated** — disabled with a clear message until configured; recipient typed by the
  operator (the workbook has no email column).
- **Auth.** The local single-operator build serves the operator API without a Bearer gate (the earlier
  operator-key prompt was removed to cut friction). *If deployed beyond a trusted local machine, restore an
  auth layer (see Open questions).*

---

## Verification status
- **67 automated tests pass** (`pytest`): ingest, XIRR/exits/proration, advisory reconciliation, charts,
  column mapping, Tavily client (zero-egress gate, graceful degradation, no key-leak), and the operator API
  (syndicate render, settings round-trip, research-without-key).
- **PDFs** render via WeasyPrint and were visually verified (Inter throughout, no Times; color-coded table).
- **SPA** builds clean (`tsc` strict + Vite) and key flows were driven + screenshotted via headless Chrome.

> **macOS run note:** WeasyPrint needs `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib`, and the server must
> launch via `python -m uvicorn …` (the `.venv/bin/uvicorn` `#!/bin/sh` shebang and `nohup` strip `DYLD_*`
> under SIP). See README.

---

## Success metrics (proposed)
| Metric | Target | How measured |
|---|---|---|
| Time to full quarter pack (81+1 PDFs) | < 10 min from upload | wall-clock of upload → zip ready |
| Numbers trusted without manual re-check | reconciliation `info`-only (no `warn`) | reconcile flag severities |
| Reports sent without manual editing | ≥ 90% use generated narrative as-is | compose edits / sends |

---

## Open questions
| Question | Impact | Owner | Status |
|---|---|---|---|
| Re-introduce an auth layer for any non-local deployment? | Security of the open operator API | Architect | Open |
| Default narrative quality with the bundled local model (gemma) returns sparse output | AI email/narrative usefulness | PM/Eng | Open — deterministic fallback covers it; a stronger model improves it |
| Persist a "quarter" entity for historical comparison / multi-vintage | Scale-layer roadmap | PM | Deferred |

---

*Generated with the Product Manager agent · reflects the implementation as of this build.*
