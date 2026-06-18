---
document_type: technical_architecture
version: "1.0.0"
status: draft
created_by: system_architect
project: "kstreet-quarterly-reporting"
depends_on:
  - document: "01-requirements/product-requirements.md"
    version: ">=1.0.0"
  - document: "02-design/design-brief.md"
    version: ">=1.0.0"
---

# Technical Architecture: K Street Quarterly Reporting

---

## Technical Requirements

### Functional Requirements (from User Stories)

| ID | User Story | Technical Requirement |
|----|------------|----------------------|
| US-001 | One-action generation via tkinter file picker | Subprocess-safe Python engine callable from GUI; deterministic output directory layout; no CLI required |
| US-002 | Investor statement PDF with capital, value, distributions, IRR, MOIC, holdings, allocation | Jinja2 HTML template rendered to PDF via WeasyPrint; per-investor data slice; all computed metrics embedded |
| US-003 | Reconciled pro-rata + fee-net math | `pro_rata = investor_commitment / deal_total_commitments`; fee-net investor figures separated from gross portfolio figures; numpy_financial for IRR/MOIC |
| US-004 | Pre-send validation gate | Reconciliation checks run before any PDF is written; structured error list returned; named failing rows surfaced to operator |
| US-005 | Workbook input contract | pydantic v2 models for every ingested row/sheet; openpyxl reader with column-name validation; human-readable error messages |
| US-006 | Investor portal login via magic-link | FastAPI endpoint issues token; Resend delivers email; token table with TTL + single-use flag; session cookie issued on redemption |
| US-007 | Per-investor access isolation | SQLAlchemy query always scopes by `investor_id` from session; no investor ID accepted from URL path without ownership check |

### Non-Functional Requirements

| Category | Target | Notes |
|----------|--------|-------|
| Concurrency | ~81 simultaneous users | SQLite acceptable in dev; PostgreSQL in prod handles this trivially |
| Portal latency | <500 ms statement load | Pre-generated PDFs served as static files; no on-demand rendering |
| Availability | Best-effort quarterly | Single-instance VPS; no HA required for MVP |
| Data retention | Indefinite | Statements are tax records; no automated deletion |
| PDF generation time | <60 s per full run (82 PDFs) | Benchmark target; WeasyPrint is CPU-bound |

### Security Requirements

| ID | Requirement |
|----|-------------|
| SEC-PM-001 | Per-investor isolation enforced server-side; direct URL guessing returns 403 |
| SEC-PM-002 | Magic-link tokens: 32-byte random, 15-min TTL, single-use, no account enumeration |
| SEC-PM-003 | PDFs contain financial PII; encrypt at rest, HTTPS only, no world-readable output paths |
| SEC-PM-004 | Define retention and access policy for stored PDFs and prior-quarter data |
| SEC-PM-006 | Operator capabilities (generate, publish) strictly separated from investor capabilities (read own) |

---

## Technology Stack

### Core Decisions

| Layer | Technology | Version | Justification | Alternatives Considered |
|-------|-----------|---------|---------------|------------------------|
| Language | Python | 3.11 | Operator (Maya) is Python-fluent; rich ecosystem for Excel, PDF, finance math; single language for all layers | Node.js — no Excel/PDF ecosystem parity; Go — no openpyxl equivalent |
| Excel parsing | openpyxl | >=3.1 | Native `.xlsx` read/write without COM automation; Maya already uses Excel on macOS | xlrd — read-only, no `.xlsx` write; pandas — heavier dependency for simple cell reads |
| Financial math | numpy_financial | >=1.0 | IRR/MOIC with correct sign conventions; minimal dep surface vs. full numpy | scipy — overkill; manual Newton-Raphson — error-prone |
| PDF rendering | WeasyPrint | >=60 | HTML/CSS → PDF with full layout control; same Jinja2 templates used for portal preview | ReportLab — imperative, brittle; pdfkit/wkhtmltopdf — binary dep, macOS path issues |
| Templating | Jinja2 | >=3.1 | Single template language for PDF + portal HTML; operator-editable; already bundled with FastAPI | Mako — less ecosystem; Chameleon — unfamiliar |
| Validation | pydantic v2 | >=2.5 | Fast Rust-backed validation; clear error messages; integrates with FastAPI natively | marshmallow — slower; dataclasses — no coercion |
| Web framework | FastAPI | >=0.110 | Async, OpenAPI docs auto-generated, pydantic-native, lightweight; Maya will use the portal | Django — too heavy for read-only portal; Flask — no async, manual validation |
| ORM | SQLAlchemy 2.0 | >=2.0 | Typed ORM with async support; smooth SQLite→PostgreSQL migration via same models | Tortoise ORM — smaller community; raw SQL — no migration tooling |
| Dev DB | SQLite | 3.x | Zero-config; runs on Maya's laptop during dev/testing; sufficient for 81 investors | PostgreSQL locally — Docker dependency |
| Prod DB | PostgreSQL | 16 | Concurrent reads, proper `FOR UPDATE SKIP LOCKED` for token redemption race prevention; managed on Render/Railway | MySQL — no `SKIP LOCKED`; MongoDB — no relational integrity |
| Email delivery | Resend | API v1 | Simple REST API; reliable deliverability; generous free tier (3,000/mo); Python SDK | SendGrid — more complex; SES — AWS account overhead |
| Frontend | Jinja2 server-side HTML | — | Portal is read-only; no interactive state; no JavaScript framework needed; zero build toolchain | React/Next.js — massive overkill for read-only; HTMX — acceptable alternative if dynamic interactions added later |
| GUI launcher | tkinter | stdlib | Ships with Python; no extra dep; Maya needs file picker without opening a terminal | PyQt6 — license/size overhead; Click TUI — requires terminal |
| Package manager | uv + pyproject.toml | >=0.1.40 | 10-100x faster than pip; lockfile reproducibility; PEP 517 compliant | Poetry — slower resolver; pip-tools — two-step workflow |

### Dependency Groups (pyproject.toml)

```toml
[project]
name = "kstreet-quarterly-reporting"
requires-python = ">=3.11"

[project.dependencies]
openpyxl = ">=3.1"
numpy-financial = ">=1.0"
weasyprint = ">=60"
jinja2 = ">=3.1"
pydantic = ">=2.5"
fastapi = ">=0.110"
uvicorn = {extras = ["standard"], version = ">=0.27"}
sqlalchemy = {extras = ["asyncio"], version = ">=2.0"}
aiosqlite = ">=0.19"       # dev
asyncpg = ">=0.29"         # prod
resend = ">=0.7"
python-multipart = ">=0.0.9"
itsdangerous = ">=2.1"     # signed session cookies

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "httpx", "ruff", "mypy"]
```

---

## Data Model

### Entity Definitions

#### 1. `investors`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | Generated server-side |
| `email` | VARCHAR(254) | UNIQUE, not null | Lowercase-normalized on insert |
| `full_name` | VARCHAR(200) | not null | Display name on statement |
| `entity_name` | VARCHAR(200) | nullable | Legal entity (e.g., "Smith Family Trust") |
| `is_active` | BOOLEAN | default true | Soft-disable without deleting |
| `created_at` | TIMESTAMPTZ | not null, default now() | |
| `updated_at` | TIMESTAMPTZ | not null, default now() | Auto-updated via trigger |

Indexes: `UNIQUE(email)`, `INDEX(is_active)`

---

#### 2. `deals`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | |
| `deal_name` | VARCHAR(200) | UNIQUE, not null | Matches "IRR by Investment" sheet row |
| `total_commitment` | NUMERIC(18,4) | not null | Sum of all investor commitments to this deal |
| `gross_irr` | NUMERIC(8,6) | nullable | Gross IRR from workbook |
| `gross_moic` | NUMERIC(8,4) | nullable | Gross MOIC from workbook |
| `entry_date` | DATE | nullable | First investment date |
| `status` | VARCHAR(20) | not null | `active` \| `realized` \| `written_off` |
| `created_at` | TIMESTAMPTZ | not null, default now() | |

Indexes: `UNIQUE(deal_name)`, `INDEX(status)`

---

#### 3. `commitments`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | |
| `investor_id` | UUID | FK → investors.id, not null | |
| `deal_id` | UUID | FK → deals.id, not null | |
| `commitment_amount` | NUMERIC(18,4) | not null | Raw $ commitment |
| `pro_rata_pct` | NUMERIC(10,8) | not null | `commitment_amount / deal.total_commitment` |
| `contributed_capital` | NUMERIC(18,4) | not null | Actual capital called |
| `distributions` | NUMERIC(18,4) | default 0 | Cash returned |
| `current_value` | NUMERIC(18,4) | not null | FMV as of quarter end |
| `fee_net_irr` | NUMERIC(8,6) | nullable | Fee-net IRR for this investor-deal pair |
| `fee_net_moic` | NUMERIC(8,4) | nullable | Fee-net MOIC |
| `created_at` | TIMESTAMPTZ | not null, default now() | |

Indexes: `UNIQUE(investor_id, deal_id)`, `INDEX(investor_id)`, `INDEX(deal_id)`

---

#### 4. `quarters`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | |
| `label` | VARCHAR(10) | UNIQUE, not null | e.g., `"2024-Q3"` |
| `period_end_date` | DATE | not null | Quarter end date |
| `status` | VARCHAR(20) | not null | `draft` \| `published` |
| `published_at` | TIMESTAMPTZ | nullable | Set when operator publishes |
| `published_by` | VARCHAR(254) | nullable | Operator email at publish time |
| `source_file_hash` | VARCHAR(64) | not null | SHA-256 of input workbook |
| `created_at` | TIMESTAMPTZ | not null, default now() | |

Indexes: `UNIQUE(label)`, `INDEX(status)`, `INDEX(period_end_date DESC)`

---

#### 5. `statements`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | |
| `quarter_id` | UUID | FK → quarters.id, not null | |
| `investor_id` | UUID | FK → investors.id, not null | |
| `statement_type` | VARCHAR(20) | not null | `investor` \| `syndicate` |
| `file_path` | VARCHAR(500) | not null | Relative path within encrypted storage root |
| `file_size_bytes` | INTEGER | not null | |
| `sha256_checksum` | VARCHAR(64) | not null | Integrity check |
| `generated_at` | TIMESTAMPTZ | not null | Engine run timestamp |
| `is_accessible` | BOOLEAN | default false | Flipped to true when quarter published |
| `created_at` | TIMESTAMPTZ | not null, default now() | |

Indexes: `UNIQUE(quarter_id, investor_id, statement_type)`, `INDEX(investor_id)`, `INDEX(quarter_id, is_accessible)`

---

#### 6. `magic_links`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | UUID | PK, not null | |
| `investor_id` | UUID | FK → investors.id, not null | |
| `token_hash` | VARCHAR(64) | UNIQUE, not null | SHA-256 of raw token; raw token never stored |
| `expires_at` | TIMESTAMPTZ | not null | `created_at + 15 minutes` |
| `used_at` | TIMESTAMPTZ | nullable | Set on first redemption; null = unused |
| `created_at` | TIMESTAMPTZ | not null, default now() | |
| `requester_ip` | INET | nullable | Audit trail |

Indexes: `UNIQUE(token_hash)`, `INDEX(investor_id, used_at)`, partial index `WHERE used_at IS NULL AND expires_at > NOW()`

---

#### 7. `audit_logs`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | BIGSERIAL | PK, not null | Append-only; integer for insert speed |
| `actor_type` | VARCHAR(20) | not null | `investor` \| `operator` \| `system` |
| `actor_id` | VARCHAR(254) | not null | investor UUID or operator email |
| `action` | VARCHAR(60) | not null | e.g., `login.magic_link_issued`, `statement.downloaded`, `quarter.published` |
| `resource_type` | VARCHAR(40) | nullable | e.g., `statement`, `quarter` |
| `resource_id` | VARCHAR(36) | nullable | UUID of affected resource |
| `ip_address` | INET | nullable | |
| `user_agent` | TEXT | nullable | |
| `metadata` | JSONB | nullable | Action-specific details |
| `created_at` | TIMESTAMPTZ | not null, default now() | |

Indexes: `INDEX(actor_id, created_at DESC)`, `INDEX(action, created_at DESC)`, `INDEX(resource_type, resource_id)`

---

### ER Diagram

```
┌─────────────┐       ┌──────────────┐       ┌─────────────┐
│  investors  │       │  commitments │       │    deals    │
│─────────────│       │──────────────│       │─────────────│
│ id (PK)     │◄──────│ investor_id  │──────►│ id (PK)     │
│ email       │       │ deal_id      │       │ deal_name   │
│ full_name   │       │ commitment_  │       │ total_      │
│ entity_name │       │   amount     │       │   commit.   │
│ is_active   │       │ pro_rata_pct │       │ gross_irr   │
└──────┬──────┘       │ contributed_ │       │ gross_moic  │
       │              │   capital    │       │ status      │
       │              │ distributions│       └─────────────┘
       │              │ current_value│
       │              │ fee_net_irr  │
       │              │ fee_net_moic │
       │              └──────────────┘
       │
       ├──────────────────────────────────────────────────┐
       │                                                  │
       ▼                                                  ▼
┌─────────────┐       ┌──────────────┐       ┌───────────────┐
│ magic_links │       │  statements  │       │    quarters   │
│─────────────│       │──────────────│       │───────────────│
│ id (PK)     │       │ id (PK)      │       │ id (PK)       │
│ investor_id │       │ quarter_id   │──────►│ label         │
│ token_hash  │       │ investor_id  │       │ period_end_   │
│ expires_at  │       │ statement_   │       │   date        │
│ used_at     │       │   type       │       │ status        │
│ requester_ip│       │ file_path    │       │ published_at  │
└─────────────┘       │ sha256_      │       │ published_by  │
                      │   checksum   │       │ source_file_  │
                      │ is_accessible│       │   hash        │
                      └──────────────┘       └───────────────┘

                      ┌──────────────┐
                      │  audit_logs  │
                      │──────────────│
                      │ id (PK)      │
                      │ actor_type   │
                      │ actor_id     │
                      │ action       │
                      │ resource_type│
                      │ resource_id  │
                      │ metadata     │
                      └──────────────┘
```

---

## API Design

All endpoints are prefixed `/api/v1/`. Authentication state: either a valid session cookie (investor, established via magic-link flow) or a static operator API key passed as `X-Operator-Key` header.

### Authentication Endpoints

#### `POST /api/v1/auth/magic-link`

Request a magic-link email. No enumeration: always returns 200 regardless of whether email exists.

**Request**
```json
{ "email": "investor@example.com" }
```

**Response 200**
```json
{ "message": "If that email is registered, a login link has been sent." }
```

**Response 422** — malformed email
```json
{ "detail": [{ "loc": ["body", "email"], "msg": "value is not a valid email address" }] }
```

**Behavior**: If email found → create `magic_links` row (token_hash = SHA-256(secrets.token_urlsafe(32))), send email via Resend with `?token=<raw_token>`, log `login.magic_link_issued`. If email not found → log `login.unknown_email_attempt`, return identical 200.

---

#### `GET /api/v1/auth/verify`

Redeem a magic-link token and establish session.

**Query params**: `token=<raw_token>`

**Response 302** (redirect to `/portal/`) — sets `HttpOnly; Secure; SameSite=Lax` session cookie

**Response 400**
```json
{ "detail": "This link has expired or already been used." }
```

**Behavior**: Hash incoming token, look up `magic_links WHERE token_hash = ? AND used_at IS NULL AND expires_at > NOW()` using `SELECT ... FOR UPDATE SKIP LOCKED` (PostgreSQL) to prevent race on double-redemption. On success: set `used_at = NOW()`, issue signed session cookie (itsdangerous `TimestampSigner`), log `login.session_created`.

---

#### `POST /api/v1/auth/logout`

**Auth**: Session cookie (investor)

**Response 200**
```json
{ "message": "Logged out." }
```

Clears session cookie. Logs `login.session_destroyed`.

---

### Investor Portal Endpoints

All require valid session cookie. All queries are scoped `WHERE investor_id = session.investor_id`.

#### `GET /api/v1/portal/me`

**Response 200**
```json
{
  "investor_id": "uuid",
  "full_name": "Jane Doe",
  "entity_name": "Doe Family LP",
  "email": "jane@example.com"
}
```

---

#### `GET /api/v1/portal/quarters`

Returns published quarters for which the authenticated investor has a statement.

**Response 200**
```json
{
  "quarters": [
    {
      "quarter_id": "uuid",
      "label": "2024-Q3",
      "period_end_date": "2024-09-30",
      "published_at": "2024-10-15T14:30:00Z",
      "has_statement": true
    }
  ]
}
```

---

#### `GET /api/v1/portal/statements/{quarter_id}`

Returns metadata for the investor's statement for a given quarter.

**Auth check**: `statements WHERE investor_id = session.investor_id AND quarter_id = ? AND is_accessible = true`

**Response 200**
```json
{
  "statement_id": "uuid",
  "quarter_label": "2024-Q3",
  "period_end_date": "2024-09-30",
  "file_size_bytes": 245678,
  "generated_at": "2024-10-14T22:15:00Z"
}
```

**Response 403**
```json
{ "detail": "Statement not found or not accessible." }
```

Note: 403 (not 404) to avoid confirming existence of other investors' statements.

---

#### `GET /api/v1/portal/statements/{quarter_id}/download`

Streams the PDF to the investor.

**Auth check**: Same ownership check as above.

**Response 200** — `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="KStreet_2024Q3_JaneDoe.pdf"`

**Response 403** — ownership check failed

**Behavior**: File is served from encrypted storage root via Python streaming response (never from a world-accessible static URL). Logs `statement.downloaded`.

---

### Operator Endpoints

All require `X-Operator-Key: <static-secret>` header. Operator key stored as environment variable, never in DB.

#### `POST /api/v1/operator/quarters`

Create a new quarter record (before running engine).

**Request**
```json
{
  "label": "2024-Q3",
  "period_end_date": "2024-09-30"
}
```

**Response 201**
```json
{ "quarter_id": "uuid", "label": "2024-Q3", "status": "draft" }
```

**Response 409** — label already exists
```json
{ "detail": "Quarter 2024-Q3 already exists." }
```

---

#### `GET /api/v1/operator/quarters`

**Response 200**
```json
{
  "quarters": [
    { "quarter_id": "uuid", "label": "2024-Q3", "status": "draft", "period_end_date": "2024-09-30", "published_at": null }
  ]
}
```

---

#### `POST /api/v1/operator/quarters/{quarter_id}/publish`

Flip all `statements.is_accessible = true` for this quarter. Idempotent.

**Request** (optional)
```json
{ "notify_investors": true }
```

**Response 200**
```json
{
  "quarter_id": "uuid",
  "label": "2024-Q3",
  "status": "published",
  "published_at": "2024-10-15T14:30:00Z",
  "statements_published": 81
}
```

**Response 400** — quarter already published
```json
{ "detail": "Quarter 2024-Q3 is already published." }
```

**Response 400** — no statements uploaded yet
```json
{ "detail": "Cannot publish: no statements exist for this quarter." }
```

---

#### `POST /api/v1/operator/statements/upload`

Upload a generated PDF for a specific investor/quarter (called by the engine after generation).

**Request**: `multipart/form-data`
- `quarter_id`: UUID
- `investor_id`: UUID
- `statement_type`: `investor` | `syndicate`
- `file`: PDF binary

**Response 201**
```json
{
  "statement_id": "uuid",
  "quarter_id": "uuid",
  "investor_id": "uuid",
  "file_size_bytes": 245678,
  "sha256_checksum": "abc123..."
}
```

---

#### `GET /api/v1/operator/statements/{statement_id}/download`

Download any statement (operator audit / review).

**Response 200** — PDF stream

---

#### `GET /api/v1/operator/audit-log`

**Query params**: `actor_id`, `action`, `from_date`, `to_date`, `limit` (default 100), `offset`

**Response 200**
```json
{
  "total": 342,
  "entries": [
    {
      "id": 1234,
      "actor_type": "investor",
      "actor_id": "uuid",
      "action": "statement.downloaded",
      "resource_type": "statement",
      "resource_id": "uuid",
      "ip_address": "1.2.3.4",
      "created_at": "2024-10-16T09:22:11Z"
    }
  ]
}
```

---

### Error Response Schema (All Endpoints)

```json
{
  "detail": "Human-readable error message.",
  "error_code": "MACHINE_READABLE_CODE",
  "field_errors": [
    { "field": "email", "message": "Not a valid email address." }
  ]
}
```

| HTTP Code | Meaning |
|-----------|---------|
| 400 | Bad request / business rule violation |
| 401 | No valid session or API key |
| 403 | Authenticated but not authorized (ownership check failed) |
| 409 | Conflict (duplicate resource) |
| 422 | Pydantic validation failure |
| 500 | Unhandled server error |

---

## System Architecture

### Component Diagram

```
╔══════════════════════════════════════════════════════════════════════════╗
║  MAYA'S LAPTOP (macOS)                                                   ║
║                                                                          ║
║  ┌─────────────────────────┐                                            ║
║  │   tkinter Launcher      │  ← Double-click app.command / .app bundle  ║
║  │  ─────────────────────  │                                            ║
║  │  [Browse…] Excel file   │                                            ║
║  │  [Select Quarter]       │                                            ║
║  │  [Run Generation]  ───────────────────────────────────────┐         ║
║  │  [Progress log]         │                                  │         ║
║  └─────────────────────────┘                                  ▼         ║
║                                                  ┌───────────────────┐  ║
║                                                  │  Engine Package   │  ║
║                                                  │  kstreet.engine   │  ║
║                                                  │  ───────────────  │  ║
║                                                  │  1. reader.py     │  ║
║                                                  │     openpyxl      │  ║
║                                                  │     pydantic v2   │  ║
║                                                  │                   │  ║
║                                                  │  2. validator.py  │  ║
║                                                  │     reconcile     │  ║
║                                                  │     IRR/MOIC ties │  ║
║                                                  │     → ValidationError
║                                                  │                   │  ║
║                                                  │  3. calculator.py │  ║
║                                                  │     pro-rata      │  ║
║                                                  │     fee-net       │  ║
║                                                  │     numpy_financ. │  ║
║                                                  │                   │  ║
║                                                  │  4. renderer.py   │  ║
║                                                  │     Jinja2 →      │  ║
║                                                  │     WeasyPrint    │  ║
║                                                  │     → 82 PDFs     │  ║
║                                                  └────────┬──────────┘  ║
║                                                           │             ║
║                                              ┌────────────▼───────────┐ ║
║                                              │  Output Directory      │ ║
║                                              │  output/2024-Q3/       │ ║
║                                              │    investor/           │ ║
║                                              │      <uuid>.pdf  ×81   │ ║
║                                              │    syndicate/          │ ║
║                                              │      syndicate.pdf     │ ║
║                                              └────────────┬───────────┘ ║
║                                                           │             ║
║                                              ┌────────────▼───────────┐ ║
║                                              │  uploader.py           │ ║
║                                              │  POST /api/v1/operator/│ ║
║                                              │  statements/upload ×82 │ ║
║                                              └────────────┬───────────┘ ║
╚══════════════════════════════════════════════════════════╪═════════════╝
                                                           │ HTTPS
                                                           ▼
╔══════════════════════════════════════════════════════════════════════════╗
║  VPS (Render / Railway / Hetzner)                                        ║
║                                                                          ║
║  ┌─────────────────────────────────────────────────────────────────┐    ║
║  │  FastAPI Application  (uvicorn, single process)                 │    ║
║  │  ─────────────────────────────────────────────────────────────  │    ║
║  │                                                                 │    ║
║  │  Routers:                                                       │    ║
║  │    /api/v1/auth/*          ← magic-link issue + verify         │    ║
║  │    /api/v1/portal/*        ← investor-facing (session auth)    │    ║
║  │    /api/v1/operator/*      ← operator-facing (API key auth)    │    ║
║  │                                                                 │    ║
║  │  Middleware:                                                    │    ║
║  │    HTTPS redirect, HSTS                                        │    ║
║  │    Session cookie validation                                    │    ║
║  │    Audit log injection                                          │    ║
║  │    Rate limiter (slowapi)                                       │    ║
║  └────────┬──────────────────────────────┬──────────────────┬─────┘    ║
║           │                              │                  │          ║
║           ▼                              ▼                  ▼          ║
║  ┌────────────────┐    ┌──────────────────────┐   ┌──────────────────┐ ║
║  │  PostgreSQL 16 │    │  Encrypted File Store│   │  Resend API      │ ║
║  │  ────────────  │    │  ──────────────────  │   │  ──────────────  │ ║
║  │  investors     │    │  /data/statements/   │   │  Magic-link      │ ║
║  │  deals         │    │  2024-Q3/            │   │  email delivery  │ ║
║  │  commitments   │    │    <uuid>.pdf ×81    │   │  (TLS in-flight) │ ║
║  │  quarters      │    │  (chmod 600;         │   └──────────────────┘ ║
║  │  statements    │    │   disk encryption    │                        ║
║  │  magic_links   │    │   via LUKS/dm-crypt  │                        ║
║  │  audit_logs    │    │   or provider-       │                        ║
║  └────────────────┘    │   managed disk encr.)│                        ║
║                        └──────────────────────┘                        ║
╚══════════════════════════════════════════════════════════════════════════╝
            ▲
            │ HTTPS  (login link in email)
            │
╔═══════════╪══════════════════════════════╗
║  INVESTOR BROWSER                        ║
║                                          ║
║  1. Open magic-link from email           ║
║  2. GET /api/v1/auth/verify?token=…      ║
║  3. Redirect → /portal/                  ║
║  4. Server-rendered Jinja2 HTML          ║
║     - Quarter list                       ║
║     - Statement download button          ║
║  5. GET /api/v1/portal/statements/       ║
║       {quarter_id}/download              ║
║     → PDF streamed to browser            ║
╚══════════════════════════════════════════╝
```

### Data Flow: Generation Run

```
Excel Workbook
      │
      ▼
reader.py ──► pydantic models ──► validator.py
                                        │
                              ┌─────────┴──────────┐
                              │ PASS                │ FAIL
                              ▼                     ▼
                        calculator.py        ValidationError
                              │              (named rows)
                              ▼              displayed in
                        renderer.py          tkinter log
                        (Jinja2 + WeasyPrint)
                              │
                              ▼
                    output/2024-Q3/*.pdf
                              │
                              ▼
                        uploader.py
                     POST /api/v1/operator/
                     statements/upload
                              │
                              ▼
                  [Maya clicks Publish in portal]
                  POST /api/v1/operator/quarters/
                       {quarter_id}/publish
                              │
                              ▼
                  statements.is_accessible = true
                  (investors can now download)
```

---

## Security Architecture

### Authentication

**Operator authentication**: Static API key (minimum 32 bytes, generated via `secrets.token_urlsafe(32)`) stored as `OPERATOR_API_KEY` environment variable. Never stored in database. Validated via constant-time comparison (`hmac.compare_digest`).

**Investor authentication**: Passwordless magic-link flow.

```
secrets.token_urlsafe(32)  →  raw_token (sent in email, never stored)
hashlib.sha256(raw_token)  →  token_hash (stored in magic_links table)

On verify:
  incoming_token → SHA-256 → lookup token_hash
  Check: used_at IS NULL AND expires_at > NOW()
  If valid: SET used_at = NOW() (atomic with SELECT FOR UPDATE SKIP LOCKED)
  Issue: itsdangerous TimestampSigner session cookie
         HttpOnly=True, Secure=True, SameSite=Lax
         Max-Age=43200 (12 hours)
```

**Account enumeration prevention**: `POST /auth/magic-link` always returns HTTP 200 with identical body regardless of whether email exists. Response timing is normalized via `asyncio.sleep` on the fast path to prevent timing oracle.

### Authorization

**Role model**: Two roles only — `investor` (session cookie) and `operator` (API key). No RBAC table; roles are encoded in auth mechanism.

**Investor isolation (SEC-PM-001)**: Every investor query in SQLAlchemy includes `WHERE investor_id = :session_investor_id`. The investor ID is never read from the request body or URL path without ownership verification. Example enforcement pattern:

```python
async def get_statement(quarter_id: UUID, investor_id: UUID = Depends(current_investor)):
    stmt = await db.execute(
        select(Statement)
        .where(Statement.quarter_id == quarter_id)
        .where(Statement.investor_id == investor_id)   # session-scoped
        .where(Statement.is_accessible == True)
    )
    result = stmt.scalar_one_or_none()
    if result is None:
        raise HTTPException(status_code=403, detail="Statement not found or not accessible.")
```

403 (not 404) is returned to avoid confirming existence of other investors' statements (SEC-PM-001).

**Operator/investor separation (SEC-PM-006)**:
- Operator endpoints (`/api/v1/operator/*`) — gated by API key dependency; session cookie not accepted
- Investor endpoints (`/api/v1/portal/*`) — gated by session cookie dependency; API key not accepted
- The two dependency functions are separate and cannot be confused

### Data Protection

**PDFs at rest (SEC-PM-003)**:
- Files stored under a non-web-accessible root (`/data/statements/`, outside webroot)
- Directory permissions: `700` (owner = app process user)
- File permissions: `600`
- Disk-level encryption: LUKS/dm-crypt on VPS, or provider-managed encrypted volumes (Render/Railway both encrypt disks at rest)
- PDFs are never served from a static file path discoverable by URL enumeration; only via authenticated streaming endpoint

**PDFs in transit**: HTTPS enforced via HSTS header (`Strict-Transport-Security: max-age=31536000`). HTTP → HTTPS redirect at application middleware layer.

**Local output directory (SEC-PM-003)**: Engine writes PDFs to `~/Documents/KStreet/output/<quarter>/` on Maya's machine with `os.makedirs(mode=0o700)`. Output dir is not shared or synced.

**Database**: Credentials in environment variables only. No credentials in source code or pyproject.toml. `.env` file in `.gitignore`.

### Input Validation

**Workbook ingestion (US-005)**: All Excel data passes through pydantic v2 models before any computation. Type coercion is strict (no silent float→string). Missing required columns raise `WorkbookSchemaError` with sheet name + column name in plain English.

**API inputs**: FastAPI validates all request bodies against pydantic models automatically. 422 returned on schema violation.

**File upload**: MIME type checked (`application/pdf`), maximum file size enforced (10 MB), filename sanitized before storage using `pathlib.Path(...).name`.

### Data Retention (SEC-PM-004)

| Data | Retention | Rationale |
|------|-----------|-----------|
| Investor statements (PDFs) | Indefinite | Investors need for tax records; no automated deletion |
| Magic-link tokens (used/expired) | 90 days | Audit trail; purged by weekly cron after 90 days |
| Audit logs | 7 years | Financial records compliance |
| Workbook source files | Not stored server-side | Engine runs locally; source_file_hash stored for integrity |
| Session cookies | 12-hour Max-Age (client-side expiry) | No server-side session store needed |

### Rate Limiting

`slowapi` (Starlette-compatible) applied to:
- `POST /api/v1/auth/magic-link`: 5 requests / 15 minutes per IP
- `GET /api/v1/auth/verify`: 10 requests / minute per IP
- All other endpoints: 120 requests / minute per investor session

### Security Headers

```
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'
Referrer-Policy: strict-origin-when-cross-origin
```

---

## Infrastructure & Deployment

### Environments

| Environment | Purpose | Database | Host |
|-------------|---------|----------|------|
| Local (dev) | Maya's laptop, engine testing | SQLite (`dev.db`) | localhost |
| Staging | Pre-publish QA, full portal test | PostgreSQL (same host, separate DB) | Same VPS, port 8001 |
| Production | Live investor access | PostgreSQL (managed or same VPS) | VPS port 443 |

### Production Deployment (Render.com — recommended)

**Why Render over Railway/Fly/Hetzner**: Render offers a managed PostgreSQL with automated backups, free SSL, and zero-config deploys from Git. At 81 users quarterly it is sufficient. Monthly cost fits within target budget.

**Service layout**:

```
render.yaml
├── services:
│   └── web: kstreet-portal
│       runtime: python
│       buildCommand: uv sync --frozen
│       startCommand: uvicorn kstreet.portal.main:app --host 0.0.0.0 --port $PORT
│       envVars:
│         - DATABASE_URL       (from Render PostgreSQL)
│         - OPERATOR_API_KEY   (secret)
│         - RESEND_API_KEY     (secret)
│         - SESSION_SECRET_KEY (secret, 32+ bytes)
│         - PDF_STORAGE_ROOT   /data/statements
│         - ENVIRONMENT        production
│       disk:
│         name: pdf-storage
│         mountPath: /data/statements
│         sizeGB: 10
└── databases:
    └── kstreet-postgres
        plan: starter
```

### Cost Estimate

| Service | Plan | Monthly Cost |
|---------|------|-------------|
| Render Web Service (Starter) | 512 MB RAM, shared CPU | $7.00 |
| Render PostgreSQL (Starter) | 1 GB storage, daily backups | $7.00 |
| Render Persistent Disk | 10 GB (PDF storage) | $1.50 |
| Resend | Starter (free tier: 3,000 emails/mo) | $0.00 |
| Domain + SSL | Cloudflare (free) + Render TLS (free) | $0.00 |
| **Total** | | **~$15.50/mo** |

Scales to ~$30/mo if upgraded to Render Standard (1 GB RAM) for better WeasyPrint performance if needed.

### Monitoring

**Application logging**: `structlog` with JSON output; Render captures stdout. Log levels: DEBUG (dev), INFO (staging/prod). Sensitive fields (tokens, emails) never logged.

**Health check endpoint**: `GET /health` → `{ "status": "ok", "db": "connected", "version": "1.0.0" }` — used by Render's zero-downtime deploy check.

**Alerts** (Render built-in): Deploy failure notifications → email. Disk usage > 80% → email.

**Uptime monitoring**: UptimeRobot free tier — ping `/health` every 5 minutes; alert on 2 consecutive failures. Cost: $0.

**Quarterly-use pattern**: Service can be suspended between quarters via Render's suspend feature to reduce costs to ~$7/mo (DB only). Resume 1 week before publish date.

### Backup Strategy

| Asset | Method | Frequency | Retention |
|-------|--------|-----------|-----------|
| PostgreSQL | Render automated backup | Daily | 7 days (Starter plan) |
| PDFs on disk | `rclone` → Backblaze B2 bucket | Nightly | Indefinite |
| Source workbooks | Not stored server-side; Maya keeps original | — | Maya's local backup |

Backblaze B2 cost: ~1 GB/quarter × 10 quarters = 10 GB → $0.06/mo. Negligible.

### CI/CD

```
GitHub Actions:
  on: push to main
  jobs:
    test:
      - uv sync --frozen
      - pytest tests/ -x
      - ruff check .
      - mypy kstreet/
    deploy:
      needs: test
      - Render deploy hook (HTTP POST)
```

---

## Development Roadmap

### Phase 1 — Engine + Validation (Week 1)

**Goal**: Maya can pick a workbook and generate all 82 PDFs locally with full validation.

**Covers**: US-001, US-002, US-003, US-004, US-005

| Task | Must-Have Story | Acceptance Criteria |
|------|----------------|---------------------|
| `reader.py`: openpyxl parser + pydantic models for both sheets | US-005 | Malformed workbook → plain-English error |
| `validator.py`: Σ commitments = deal total; recomputed IRR/MOIC ties | US-004 | Named failing row in error output |
| `calculator.py`: pro-rata, fee-net, IRR, MOIC | US-003 | Matches expected values from existing workbook |
| `renderer.py`: Jinja2 template → WeasyPrint PDF | US-002 | All 7 fields present in PDF output |
| `launcher.py`: tkinter file picker + progress log | US-001 | No terminal needed; runs on Maya's machine |
| Pytest suite: all calculation functions, validator edge cases | — | 100% pass rate |

**Milestone deliverable**: `python -m kstreet.launcher` generates `output/2024-Q3/*.pdf` in <60 seconds on test workbook.

---

### Phase 2 — Portal Backend (Week 2)

**Goal**: PDFs uploaded to server; operator can publish; investors can log in.

**Covers**: US-006, US-007, SEC-PM-001, SEC-PM-002, SEC-PM-006

| Task | Must-Have Story | Acceptance Criteria |
|------|----------------|---------------------|
| DB migrations (Alembic): all 7 tables | — | `alembic upgrade head` runs clean on SQLite + PostgreSQL |
| Auth router: magic-link issue + verify | US-006, SEC-PM-002 | Token single-use; no enumeration; 15-min TTL |
| Operator router: upload + publish endpoints | US-001, SEC-PM-006 | API key gated; invest endpoints reject API key |
| `uploader.py`: engine calls upload API after generation | US-001 | 82 PDFs in DB + disk after run |
| Per-investor isolation enforcement | US-007, SEC-PM-001 | Direct URL guessing → 403; unit test confirms |
| Audit log on all auth + access events | SEC-PM-001 | `audit_logs` populated for every action |
| Deploy to Render staging | — | Portal reachable at staging URL |

**Milestone deliverable**: Operator API key → upload 82 PDFs → publish quarter → investor email → magic-link → can download own PDF; cannot access another investor's PDF.

---

### Phase 3 — Frontend + Hardening (Week 3)

**Goal**: Polished investor-facing portal; production deploy; security hardened.

**Covers**: All SEC-PM-* requirements; production go-live

| Task | Covers | Acceptance Criterion |
|------|--------|---------------------|
| Jinja2 HTML templates: portal homepage, quarter list, statement download | US-006 | Renders in all major browsers; mobile-readable |
| Security headers middleware | SEC-PM-003 | CSP, HSTS, X-Frame-Options in all responses |
| Rate limiting (slowapi) | SEC-PM-002 | 6th magic-link request in 15 min → 429 |
| PDF streaming (never static URL) | SEC-PM-003 | No PDF accessible without valid session |
| Disk encryption verification + permissions audit | SEC-PM-003 | `stat /data/statements` shows 700; Render disk encrypted |
| Retention cron: purge 90-day-old magic-link tokens | SEC-PM-004 | Weekly GitHub Action job |
| B2 nightly PDF backup | SEC-PM-004 | Verified restore from backup |
| Full penetration test checklist | SEC-PM-001/002/003/006 | All items pass |
| Production deploy + DNS | — | `portal.kstreetcapital.com` resolves with TLS |

**Milestone deliverable**: Production-ready portal; Maya completes a full quarterly run end-to-end with real workbook data.

---

## Technical Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| WeasyPrint font/CSS inconsistency on macOS vs. Linux | Medium | Medium | Pin WeasyPrint version; test PDF rendering in CI on Linux runner; embed fonts in template |
| IRR numerical instability (multiple sign changes in cash flows) | Low | High | numpy_financial `irr()` returns NaN on no-solution; catch and surface as warning; cross-check with workbook value |
| openpyxl formula cells returning None instead of value | Medium | High | Require data-only workbook (Excel → Save as Values before engine run); document in operator guide |
| Magic-link double-redemption race (two tabs) | Low | Medium | `SELECT FOR UPDATE SKIP LOCKED` on PostgreSQL; on SQLite dev, add unique constraint on `used_at IS NULL` partial |
| Render disk persistence limits | Low | Medium | PDFs are small (<1 MB each); 10 GB = ~2,500 quarters of data; monitor with alert |
| Maya upgrades Excel → new column order | Medium | High | pydantic models reference column names (not indices); openpyxl reads by header name |

---

## Open Technical Questions

1. **Operator portal UI**: Does Maya need a web-based operator dashboard (upload + publish via browser), or is the tkinter launcher + direct API calls sufficient? Current design assumes API key + launcher handles uploads; if web UI is needed, an operator HTML portal must be added in Phase 3.

2. **Notification emails on publish**: When `notify_investors=true` on publish, each investor receives a "your statement is ready" email. Should this include a fresh magic-link in the email body, or just a portal URL (investor generates their own link)? Including the link is better UX but increases Resend calls from 1 to 82 per quarter.

3. **Syndicate report access**: The syndicate PDF is not investor-specific. Who downloads it? Only the operator? Or specific LPs? Current design treats it as an operator-only download. Confirm scope.

4. **Excel → values-only requirement**: Does Maya know to save the workbook as values-only before running the engine? openpyxl cannot evaluate formulas. This is a workflow constraint that needs documentation and ideally a validation check in `reader.py` that detects formula cells and warns.

5. **SQLite concurrency in dev**: If Maya runs the engine and opens the portal simultaneously (unlikely but possible during testing), SQLite write-locking may cause errors. Acceptable for dev; worth documenting.

---

## Architecture Decision Records

### ADR-001: Server-side HTML (Jinja2) over SPA

**Decision**: Use Jinja2 server-rendered HTML instead of React/Next.js or HTMX.

**Context**: Portal is read-only. 81 investors view a list of quarters and download PDFs. There is no interactive state that would benefit from a client-side framework.

**Rationale**: Eliminates build toolchain (npm, bundler, node_modules), eliminates JavaScript security surface, simplifies deployment (no CDN for assets), and keeps the single-Python-developer constraint. Page response time target (<500 ms) is met by serving pre-generated PDFs and simple DB queries — no need for SPA optimizations.

**Consequences**: No real-time updates (not needed). Any future interactivity would require HTMX or a larger rework.

---

### ADR-002: SQLite (dev) → PostgreSQL (prod) via SQLAlchemy

**Decision**: Use SQLite in development, PostgreSQL in production, with the same SQLAlchemy models for both.

**Context**: Maya needs to test locally without Docker or a managed DB. Production requires proper concurrency and `SELECT FOR UPDATE SKIP LOCKED` for token redemption safety.

**Rationale**: SQLAlchemy 2.0 with `aiosqlite` (dev) and `asyncpg` (prod) provides near-identical behavior. The only divergence is the `FOR UPDATE SKIP LOCKED` clause — this is guarded by a DB-type check in the token redemption path. SQLite's WAL mode handles the rare dev concurrency case.

**Consequences**: One conditional branch in token redemption code. Migration testing should run against PostgreSQL in CI (using `pytest-postgresql` or a Render preview DB).

---

### ADR-003: No SPA auth / JWT; itsdangerous signed cookies

**Decision**: Use server-side signed session cookies (itsdangerous) instead of JWT for investor sessions.

**Context**: Portal is server-rendered. There is no JavaScript client that needs to parse a JWT. JWTs cannot be invalidated before expiry without a denylist (adding DB state anyway).

**Rationale**: Signed cookies are simpler, cannot be decoded client-side (no information leakage), and logout works cleanly by clearing the cookie. itsdangerous `TimestampSigner` provides tamper-evidence and time-based expiry without a DB lookup on every request.

**Consequences**: Session contains only the investor UUID and issue timestamp. No DB lookup on every request for session validation (the signed cookie is self-verifying). Logout clears the cookie client-side; there is no server-side session invalidation. For a quarterly-use portal with 81 users, this is acceptable.

---

### ADR-004: Operator authentication via static API key, not user account

**Decision**: Operator (Maya) authenticates via a static `OPERATOR_API_KEY` environment variable, not a database user account with its own magic-link.

**Context**: There is one operator. Adding a DB user record, separate auth flow, and role column for a single person adds complexity without benefit.

**Rationale**: A 32-byte random API key stored in the environment and compared with `hmac.compare_digest` is cryptographically sound. The key is never stored in the DB, reducing attack surface. Maya stores it in her password manager.

**Consequences**: Key rotation requires a Render environment variable update and service redeploy (~2 min). Acceptable for quarterly operations.

---

### ADR-005: Local PDF generation, not server-side

**Decision**: WeasyPrint runs on Maya's laptop (the engine), not on the server. PDFs are uploaded to the portal after generation.

**Context**: WeasyPrint is CPU-intensive. The server (Render Starter: shared CPU) would be slow and would create a timeout risk for 82 PDFs. Maya already has the Excel workbook locally.

**Rationale**: Keeps the server stateless with respect to generation. Removes WeasyPrint as a server dependency. Allows Maya to preview PDFs before uploading. Reduces server cost tier.

**Consequences**: The `uploader.py` module must handle network failures gracefully (retry with backoff). If an upload partially fails, re-running the engine + uploader must be idempotent (upsert on `UNIQUE(quarter_id, investor_id, statement_type)`).
