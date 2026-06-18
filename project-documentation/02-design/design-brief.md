---
document_type: design_brief
version: "1.0.0"
status: draft
created_by: ux_designer
project: "kstreet-quarterly-reporting"
depends_on:
  - document: "01-requirements/product-requirements.md"
    version: ">=1.0.0"
blocks:
  - "03-architecture/technical-architecture.md"
---

# Design Brief: K Street Quarterly Reporting

---

## Design Principles

### 1. Confidence Before Action
Maya's primary anxiety is shipping wrong numbers. Every irreversible action — especially publish — must be preceded by a validation summary that names specific failures, not just counts. A run that passes validation should feel unmistakably different from one that fails: distinct visual weight, distinct color, distinct copy. "9 of 9 deals validated" is more reassuring than a generic green checkmark.

### 2. Irreversibility is a Feature, Not a Bug
The publish step cannot be undone. Rather than hiding this fact, surface it explicitly. A two-step confirmation dialog with plain-language consequence copy ("This will send emails to 23 investors") is not a UX tax — it is the feature. Operators should feel the weight of the action.

### 3. Investor Portal is a Statement, Not a Dashboard
David logs in three times per year. He wants his numbers, not a product. The investor portal is a single-screen read — capital deployed, current value, distributions, IRR, MOIC — formatted for reading, not interaction. Every navigation element, filter, or secondary action that is not strictly necessary for reading that statement is a distraction to remove.

### 4. Security Constraints Are UX Constraints
The "unknown email reveals nothing" requirement must be implemented in copy, not just in code. Both the known-email and unknown-email responses on the magic-link request page use identical wording. Expired-link and reused-link pages show a clear message and a single CTA ("Request a new link") with no data bleed. These are not edge cases — they are first-class screens that need design.

### 5. Zero Terminal for Maya
The operator workflow starts from a desktop GUI (tkinter launcher). No file paths typed in a terminal. No JSON config files. The launcher is the front door; the web dashboard is the back office. If Maya needs to do something, it should be reachable from one of these two surfaces, fully mouse-driven.

---

## Information Architecture

### Surface Map

Two completely separate surfaces with no shared navigation:

```
K Street Quarterly Reporting
│
├── OPERATOR SURFACE (Maya)
│   ├── [Desktop] Launcher (tkinter)
│   │   ├── File picker — select workbook
│   │   ├── Quarter selector
│   │   └── "Run Report" button → opens browser to Dashboard
│   │
│   └── [Web] Operator Dashboard  (localhost or internal URL)
│       ├── /dashboard              — Run status + history
│       ├── /dashboard/run/:runId   — Run detail (validation results)
│       ├── /dashboard/preview/:runId — Investor statement previewer
│       └── /dashboard/audit        — Audit log  [SHOULD-HAVE, US-008]
│
└── INVESTOR SURFACE (David)
    ├── /portal                     — Magic-link request (email entry)
    ├── /portal/check-email         — "Check your inbox" confirmation
    ├── /portal/auth                — Token verification (auto-redirect)
    ├── /portal/statement           — Investor statement (authenticated)
    └── /portal/link-expired        — Expired / reused link error
```

### Navigation Model

**Operator Dashboard** — Single-level utility navigation. No sidebar, no mega-menu. A slim top bar carries the product wordmark, the current quarter label, and a single "Audit Log" text link. All primary content lives in the main content area. Breadcrumbs appear only on the Run Detail page to allow return to Dashboard.

**Investor Portal** — No persistent navigation. The authenticated statement page has no nav bar, no links to other pages. A single "Download PDF" button and a "Sign out" text link in the top-right are the only interactive elements. This is intentional — there is nothing else to navigate to.

### Navigation Model Diagram

```
OPERATOR
  Launcher ──[run triggered]──► Dashboard (/)
                                    │
                         [click run row]
                                    │
                                    ▼
                            Run Detail (/run/:id)
                                    │
                         [click "Preview"]
                                    │
                                    ▼
                            Preview (/preview/:id)
                                    │
                         [Publish confirmed]
                                    │
                                    ▼
                            Dashboard (/) ← success toast

INVESTOR
  Portal (/) ──[submit email]──► Check Email (/check-email)
                                       │
                               [click magic link in email]
                                       │
                                       ▼
                               Auth redirect (/auth?token=...)
                                   │           │
                          [valid]  │           │ [expired/reused]
                                   ▼           ▼
                            Statement      Link Expired
                           (/statement)  (/link-expired)
```

---

## User Flows

### US-001: One-Action Report Generation

Maya opens the desktop launcher, selects a workbook, selects the quarter, and triggers a full run. The system validates, processes, and returns a summary.

```
[Maya opens Launcher]
        │
        ▼
  +---------------------+
  |  Launcher Window    |
  |  [Browse…] workbook |
  |  [Q3 2025 ▼] qtr   |
  |  [Run Report]       |
  +---------------------+
        │
        │ Click "Run Report"
        │
        ▼
  [Launcher: progress bar — "Validating…"]
        │
        ├──[validation FAILS]──────────────────────────────────►
        │                                               See US-004
        │
        │──[validation PASSES]
        │
        ▼
  [Launcher: "Opening dashboard…" spinner]
  [Browser opens: /dashboard/run/:runId]
        │
        ▼
  +---------------------------------------+
  |  Run Detail — Processing              |
  |  Status: RUNNING                      |
  |  Progress bar (deal-by-deal)          |
  |  9 / 9 deals processed                |
  +---------------------------------------+
        │
        │ All deals complete
        │
        ▼
  +---------------------------------------+
  |  Run Detail — Success                 |
  |  Status: READY TO PUBLISH             |
  |  Validation: 9 / 9 passed   ✓         |
  |  Investors: 23                         |
  |  [Preview Statement] [Publish…]        |
  +---------------------------------------+
        │
        │ Click "Publish…"
        │
        ▼
  [Confirmation Dialog]
  "Send Q3 2025 reports to 23 investors?
   This action cannot be undone."
  [Cancel]  [Confirm Publish]
        │
        │ Confirm
        │
        ▼
  [Dashboard — success toast]
  "Q3 2025 published. 23 emails queued."
```

**Happy-path duration target:** Maya should be able to go from launcher open to published in under 4 minutes of wall-clock time (excluding server processing).

---

### US-004: Pre-Send Validation Gate

A workbook contains a deal with missing or invalid data. The run is blocked. Maya sees which deal failed, fixes the workbook, and re-runs.

```
[Maya triggers run — same as US-001 start]
        │
        ▼
  [Launcher: "Validating…"]
        │
        │ Validation error detected
        │
        ▼
  +---------------------------------------------+
  |  Launcher Window — Validation Failed         |
  |                                              |
  |  ● "Run blocked — 1 deal failed validation"  |
  |                                              |
  |  Deal:     Acme Corp (Q3 2025)               |
  |  Error:    Missing exit_value                |
  |  Row:      Sheet "Deals", row 14             |
  |                                              |
  |  [Open Workbook]   [Re-run after fixing]     |
  +---------------------------------------------+
        │
        │ Maya clicks "Open Workbook"
        │
        ▼
  [OS opens workbook in Excel / Numbers]
  Maya fixes row 14, saves workbook
        │
        │ Maya returns to Launcher
        │ Clicks "Re-run after fixing"
        │  (or re-clicks "Run Report" — same action)
        │
        ▼
  [Validation re-runs]
        │
        ├──[still failing]──► same error screen (updated error list)
        │
        └──[passing]──► Continue US-001 happy path
```

**Key copy constraint:** Error message must name the deal, the field, and the location (sheet + row). "Validation failed" with no specifics is a UX failure.

---

### US-006: Investor Portal Login (Magic Link)

David wants to view his Q3 statement. He navigates to the portal, enters his email, receives a magic link, clicks it, and lands on his statement.

```
[David navigates to /portal]
        │
        ▼
  +----------------------------------+
  |  K Street Investor Portal        |
  |                                  |
  |  Enter your email address        |
  |  [david@fund.com          ]      |
  |  [Send me a link]                |
  |                                  |
  |  (No account needed.             |
  |   A secure link will be emailed) |
  +----------------------------------+
        │
        │ Submit (known OR unknown email)
        │
        ▼
  +----------------------------------+
  |  Check your inbox                |
  |                                  |
  |  If an account exists for        |
  |  david@fund.com, a secure        |
  |  sign-in link is on its way.     |
  |                                  |
  |  Link expires in 15 minutes.     |
  |  [← Use a different email]       |
  +----------------------------------+
        │
        │ David clicks link in email
        │ /portal/auth?token=<token>
        │
        ▼
  [Auto-redirect: token verification]
  [Spinner: "Signing you in…"]
        │
        ├──[token valid + not expired]
        │       │
        │       ▼
        │  /portal/statement
        │  [David's statement — See Screen Inventory]
        │
        └──[token invalid / expired / already used]
                │
                ▼
           /portal/link-expired
           [See US-007]
```

**Response copy for both known and unknown emails must be identical** — same sentence, same structure. The backend decides silently whether to send an email.

---

### US-007: Per-Investor Access Isolation (Expired / Reused / Unknown Link)

David's link expires or he clicks it a second time. An attacker submits a different investor's email or a guessed token. In all cases: no data is shown, no information is leaked.

```
SCENARIO A — Expired or already-used token
─────────────────────────────────────────────
[/portal/auth?token=<expired>]
        │
        ▼
  [Redirect to /portal/link-expired]

  +----------------------------------+
  |  This link has expired           |
  |                                  |
  |  Sign-in links are single-use    |
  |  and expire after 15 minutes.    |
  |                                  |
  |  [Request a new link]            |
  +----------------------------------+

  "Request a new link" → navigates to /portal (email entry)
  No data from previous session is shown.
  No investor name, no quarter, no values.

SCENARIO B — Unknown email (no account)
─────────────────────────────────────────────
[David submits unknown@random.com on /portal]
        │
        ▼
  [IDENTICAL response to known email]

  +----------------------------------+
  |  Check your inbox                |
  |                                  |
  |  If an account exists for        |
  |  unknown@random.com, a secure    |
  |  sign-in link is on its way.     |
  |                                  |
  |  Link expires in 15 minutes.     |
  |  [← Use a different email]       |
  +----------------------------------+

  No email is sent. UI is indistinguishable from known email.

SCENARIO C — Malformed / guessed token
─────────────────────────────────────────────
[/portal/auth?token=<garbage>]
        │
        ▼
  [Redirect to /portal/link-expired]
  Same screen as Scenario A.
  No differentiation between "bad token" and "expired token."

SCENARIO D — Authenticated user attempts to access another investor's statement
─────────────────────────────────────────────
[Authenticated David manually edits URL or
 API request to request investor_id != his own]
        │
        ▼
  [Server returns 403]
  [UI redirects to /portal/link-expired or shows generic error]
  No data from the other investor is shown.
```

---

## Screen Inventory

### OPERATOR SURFACE

---

#### Screen: Launcher (Desktop — tkinter)

**Purpose:** Entry point for Maya. Select workbook + quarter, trigger run.

**Entry points:** Maya double-clicks the desktop application.

**Key components:**
- Product wordmark / title label ("K Street Report Runner")
- File path display + "Browse…" button (opens OS file picker, filters `.xlsx`)
- Quarter selector dropdown (e.g. "Q3 2025", "Q2 2025" — populated from last 8 quarters)
- "Run Report" primary button (disabled until file + quarter selected)
- Status area (replaces button area after run starts): progress bar + status message

**Data displayed:** None initially. After run: validation status, error details (deal name, field, sheet, row).

**Actions:**
- Browse: opens native OS file picker
- Run Report: triggers validation + processing; opens browser on success
- Open Workbook (error state): opens selected file in default app
- Re-run / Dismiss (error state)

**Empty state:** File path shows placeholder "No workbook selected". Run button disabled.

**Loading state:** Progress bar labeled "Validating… (deal 3 of 9)". Run button replaced by progress UI. No cancel (run is fast; cancellation complexity not warranted at MVP).

**Error state:** Red status area. Named deal + field + location. Two buttons: "Open Workbook" and "Try Again".

---

#### Screen: Operator Dashboard — Run List (/dashboard)

**Purpose:** Maya's home base. See current run status, history, navigate to run detail.

**Entry points:** Browser opened by launcher after successful start. Direct URL. Return from Run Detail via breadcrumb.

**Key components:**
- Top bar: wordmark, current quarter label, "Audit Log" text link [SHOULD-HAVE]
- "Current Run" card (pinned at top if run in progress or pending publish)
  - Quarter label, run timestamp, status badge, deal count, investor count
  - Action button: "View Details" → /dashboard/run/:runId
- Run history table: columns — Quarter, Run Date, Status, Deals, Investors, Actions
- Status badges: RUNNING (blue pulse), VALIDATION_FAILED (red), READY_TO_PUBLISH (amber), PUBLISHED (green)

**Data displayed:** Run list from most recent. Up to 8 quarters shown. Paginate or scroll beyond.

**Actions:** Click "View Details" on any row. Click "Audit Log" in nav [SHOULD-HAVE].

**Empty state:** "No runs yet. Use the launcher to generate your first report." With a subtle illustration (optional).

**Loading state:** Skeleton rows (3 rows) while fetching run list. Current Run card shows spinner if run is actively processing.

---

#### Screen: Run Detail (/dashboard/run/:runId)

**Purpose:** Full validation and processing summary for a single run. Primary action surface for publishing.

**Entry points:** From Dashboard "View Details". Direct URL (deep link from launcher).

**Key components:**
- Breadcrumb: "Dashboard / Q3 2025 Run"
- Run header: quarter, run timestamp, status badge
- Validation summary panel:
  - Pass/fail count ("9 of 9 deals validated" or "1 of 9 failed")
  - Expandable deal-by-deal table: deal name, status icon, error message (if any)
- Processing progress (if RUNNING): animated progress bar, current deal name
- Summary stats (if READY_TO_PUBLISH or PUBLISHED): investor count, total capital deployed, total distributions
- Action bar (sticky bottom on scroll):
  - [Preview Statement] button → /dashboard/preview/:runId [SHOULD-HAVE, US-011]
  - [Publish…] primary button (disabled if VALIDATION_FAILED or already PUBLISHED)
  - Published state: button replaced by "Published [timestamp]" label

**Confirmation dialog (on Publish click):**
- Modal overlay
- Title: "Publish Q3 2025 Reports?"
- Body: "This will send secure sign-in links to 23 investors. This action cannot be undone."
- Buttons: [Cancel] [Confirm Publish] (destructive primary style)

**Data displayed:** Validation results per deal. Run metadata. Summary totals.

**Actions:** Preview, Publish (gated), back via breadcrumb.

**Empty state:** N/A — screen only reached via a real run ID.

**Loading state:** Validation table shows skeleton rows while processing. Status badge pulses if RUNNING.

---

#### Screen: Statement Preview (/dashboard/preview/:runId) [SHOULD-HAVE — US-011]

**Purpose:** Maya can review exactly what an investor will see before publishing.

**Entry points:** "Preview Statement" button on Run Detail.

**Key components:**
- Breadcrumb: "Dashboard / Q3 2025 Run / Preview"
- Investor selector dropdown ("Viewing as: David Chen — david@fund.com")
- Statement panel: renders the investor statement component in read-only preview mode
- "Back to Run" button (no publish action available from this screen — publish only from Run Detail)
- Banner: "Preview mode — not published"

**Data displayed:** Full investor statement for selected investor.

**Actions:** Switch investor in dropdown. Back to Run Detail.

**Empty state / Loading state:** Spinner while loading statement data.

---

#### Screen: Audit Log (/dashboard/audit) [SHOULD-HAVE — US-008]

**Purpose:** Record of all runs, publish actions, and system events. Secondary screen.

**Entry points:** "Audit Log" link in top nav.

**Key components:**
- Table: Timestamp, Actor (system/operator), Event type, Detail, Run ID
- Filter: by event type, by quarter

**Data displayed:** Chronological event log.

**Actions:** Filter. Paginate. No destructive actions.

---

### INVESTOR SURFACE

---

#### Screen: Magic-Link Request (/portal)

**Purpose:** David's entry point. Submit email to receive a sign-in link.

**Entry points:** Direct URL shared by operator. Bottom of investor statement emails.

**Key components:**
- K Street wordmark / logo (minimal)
- Headline: "Sign in to your investor portal"
- Email input (type=email, autofocus)
- "Send me a link" submit button
- Subtext: "No password needed. We'll email you a secure sign-in link."
- Footer: K Street contact email

**Data displayed:** None.

**Actions:** Submit email. Inline validation: "Please enter a valid email address" on malformed input (client-side only — no server-side hint about account existence).

**Empty state:** Email field empty, button inactive until non-empty input.

**Loading state:** Button shows spinner + "Sending…" text for 1–2s while request completes. Then auto-navigate to /portal/check-email regardless of server response.

---

#### Screen: Check Email (/portal/check-email)

**Purpose:** Confirmation that the request was received. Identical for known and unknown emails.

**Entry points:** Redirect from /portal after email submission.

**Key components:**
- Envelope illustration (simple, monochrome)
- Headline: "Check your inbox"
- Body copy: "If an account exists for [email], a secure sign-in link is on its way. It expires in 15 minutes."
- "Use a different email" text link → back to /portal
- Footer: K Street contact email

**Data displayed:** The submitted email address (echoed back for confirmation only — not a security disclosure since the user typed it themselves).

**Actions:** "Use a different email" link only. No resend button at MVP (prevents enumeration via timing on resend).

**Empty state:** N/A.

**Loading state:** N/A — static confirmation screen.

---

#### Screen: Auth Redirect (/portal/auth)

**Purpose:** Token verification. Not a "real" screen — it is a loading/redirect interstitial.

**Entry points:** Magic link in email.

**Key components:**
- Centered spinner
- Copy: "Signing you in…"
- No navigation elements

**Data displayed:** None.

**Actions:** None (automatic redirect based on token validity).

**States:**
- In-progress: spinner + "Signing you in…"
- Valid token → redirect to /portal/statement
- Invalid/expired → redirect to /portal/link-expired

---

#### Screen: Investor Statement (/portal/statement)

**Purpose:** David's read-only view of his quarterly position. This is the product for the investor.

**Entry points:** Successful token verification redirect.

**Key components:**
- Top bar: K Street wordmark, "Q3 2025" quarter label, [Download PDF] button, "Sign out" text link
- Statement header card:
  - Investor name ("Welcome, David Chen")
  - Quarter + year
  - Report generated date
- Key metrics strip (4 cards, responsive grid):
  - Capital Invested (USD, formatted)
  - Current Value (USD, formatted)
  - Total Distributions (USD, formatted)
  - IRR (%, formatted to 1 decimal)
  - MOIC (×, formatted to 2 decimal)
- Portfolio table: one row per deal — Deal Name, Investment Date, Capital Deployed, Current Value, Status
- Quarter-over-quarter delta indicators on key metrics [SHOULD-HAVE — US-009]: small arrow + delta value beneath each metric card
- Footer: disclaimer copy, K Street contact info

**Data displayed:** Investor-specific financial data only. No data from other investors accessible.

**Actions:**
- Download PDF: triggers server-side PDF generation, browser downloads file
- Sign out: clears session cookie/token, redirects to /portal

**Empty state:** If investor has no deals in the selected quarter: "No positions to display for Q3 2025. Contact K Street for questions." — this is an edge case but must be handled.

**Loading state:** Skeleton metric cards + skeleton table rows while data loads. Top bar and header render immediately (from session data).

**Mobile layout:** Metric cards stack to 2×2 grid (2 columns). Portfolio table collapses to card-per-deal layout on viewports below 640px. PDF download button remains visible in top bar.

---

#### Screen: Link Expired (/portal/link-expired)

**Purpose:** Safe, non-leaking error screen for expired, reused, or invalid tokens.

**Entry points:** Token verification failure. Any attempted access to /portal/statement without valid session.

**Key components:**
- Simple icon (clock or lock, monochrome)
- Headline: "This link has expired"
- Body: "Sign-in links are single-use and expire after 15 minutes."
- [Request a new link] primary button → /portal
- Footer: K Street contact email

**Data displayed:** None. No investor name, no quarter, no prior session data.

**Actions:** "Request a new link" → /portal.

**Identical for:** expired token, already-used token, malformed token, direct URL access without session.

---

## Component Inventory

Reusable components extracted from the screen inventory above:

### Operator Components

| Component | Variants | Used On |
|---|---|---|
| `StatusBadge` | RUNNING, VALIDATION_FAILED, READY_TO_PUBLISH, PUBLISHED | Dashboard, Run Detail |
| `RunCard` | compact (list), expanded (detail) | Dashboard |
| `ValidationTable` | with errors, all-pass | Run Detail |
| `DealRow` | pass, fail (with error message) | ValidationTable |
| `PublishConfirmDialog` | — | Run Detail |
| `ProgressBar` | indeterminate, determinate with label | Launcher, Run Detail |
| `TopBar` (operator) | — | Dashboard, Run Detail, Preview, Audit Log |
| `Breadcrumb` | 1-level, 2-level | Run Detail, Preview |
| `StatSummaryCard` | — | Run Detail |
| `InvestorSelector` | — | Preview |
| `AuditTable` | — | Audit Log |
| `Toast` | success, error | Dashboard (post-publish) |

### Investor Components

| Component | Variants | Used On |
|---|---|---|
| `PortalTopBar` | authenticated, unauthenticated | Statement, all portal screens |
| `MetricCard` | with delta [SHOULD-HAVE], without delta | Statement |
| `MetricStrip` | 4-up grid → 2-up mobile | Statement |
| `PortfolioTable` | desktop table, mobile card stack | Statement |
| `DealCard` (mobile) | — | PortfolioTable (mobile) |
| `EmailForm` | idle, loading, error | Magic-Link Request |
| `ConfirmationPanel` | — | Check Email |
| `ErrorPanel` | link-expired | Link Expired |
| `LoadingInterstitial` | — | Auth Redirect |
| `PDFDownloadButton` | idle, loading | Statement |
| `SkeletonMetricCard` | — | Statement (loading) |
| `SkeletonTableRow` | — | Statement (loading) |

### Shared / Cross-Surface

| Component | Used On |
|---|---|
| `Spinner` | Launcher, Auth Redirect, PDFDownloadButton |
| `InputField` | EmailForm, (future: any form) |
| `PrimaryButton` | All CTAs |
| `TextLink` | Navigation, secondary actions |
| `Wordmark` | All top bars |

---

## Design Token Recommendations

**Recommended framework: Tailwind CSS v3** (utility-first; minimal bundle; no runtime; well-suited to a small portal with infrequent design changes; no component library lock-in needed at this product scale).

### Color

All colors defined as CSS custom properties, mapped to Tailwind's `extend.colors` config.

**Brand palette:**

| Token | Hex | Tailwind key | Usage |
|---|---|---|---|
| `color-brand-primary` | `#1B3A5C` | `brand-primary` | Top bars, primary buttons, wordmark |
| `color-brand-accent` | `#2D7DD2` | `brand-accent` | Links, focus rings, metric values |
| `color-brand-surface` | `#F5F7FA` | `brand-surface` | Page backgrounds |

**Semantic status colors:**

| Token | Hex | Tailwind key | Usage |
|---|---|---|---|
| `color-status-running` | `#3B82F6` | `blue-500` | RUNNING badge |
| `color-status-failed` | `#EF4444` | `red-500` | VALIDATION_FAILED badge, error text |
| `color-status-ready` | `#F59E0B` | `amber-500` | READY_TO_PUBLISH badge |
| `color-status-published` | `#22C55E` | `green-500` | PUBLISHED badge, success states |

**Neutral palette:**

| Token | Hex | Tailwind key | Usage |
|---|---|---|---|
| `color-neutral-900` | `#111827` | `gray-900` | Body text |
| `color-neutral-700` | `#374151` | `gray-700` | Secondary text |
| `color-neutral-400` | `#9CA3AF` | `gray-400` | Placeholder, disabled |
| `color-neutral-200` | `#E5E7EB` | `gray-200` | Borders, dividers |
| `color-neutral-50` | `#F9FAFB` | `gray-50` | Card backgrounds |
| `color-white` | `#FFFFFF` | `white` | Card surfaces, modal backgrounds |

**Delta indicators (SHOULD-HAVE — US-009):**

| Token | Usage |
|---|---|
| `color-delta-positive` → `#16A34A` (green-600) | Positive QoQ change |
| `color-delta-negative` → `#DC2626` (red-600) | Negative QoQ change |
| `color-delta-neutral` → `#6B7280` (gray-500) | No change |

### Typography

Font stack: `Inter` (Google Fonts, self-hosted for performance) with system-ui fallback.

| Token | Size | Weight | Line Height | Usage |
|---|---|---|---|---|
| `text-display` | 28px / 1.75rem | 700 | 1.2 | Page titles (statement header) |
| `text-heading-1` | 22px / 1.375rem | 700 | 1.3 | Section headings |
| `text-heading-2` | 18px / 1.125rem | 600 | 1.35 | Card titles, dialog titles |
| `text-body-lg` | 16px / 1rem | 400 | 1.6 | Body copy, table cells |
| `text-body-sm` | 14px / 0.875rem | 400 | 1.5 | Secondary copy, labels, nav |
| `text-label` | 12px / 0.75rem | 500 | 1.4 | Badges, status labels, metadata |
| `text-mono` | 14px / 0.875rem | 400 | 1.5 | Financial values, deal IDs |

Financial values (IRR, MOIC, capital) use `font-mono` to ensure tabular alignment in the portfolio table.

### Spacing

8-point grid system. All spacing values are multiples of 4px (Tailwind default scale suffices):

| Token | Value | Tailwind class | Usage |
|---|---|---|---|
| `space-1` | 4px | `p-1` / `m-1` | Tight internal padding |
| `space-2` | 8px | `p-2` / `m-2` | Badge padding, icon gaps |
| `space-3` | 12px | `p-3` / `m-3` | Small card padding |
| `space-4` | 16px | `p-4` / `m-4` | Standard component padding |
| `space-6` | 24px | `p-6` / `m-6` | Card padding, section gaps |
| `space-8` | 32px | `p-8` / `m-8` | Page-level padding |
| `space-12` | 48px | `p-12` / `m-12` | Major section breaks |
| `space-16` | 64px | `p-16` / `m-16` | Page top/bottom padding |

### Border Radius

| Token | Value | Usage |
|---|---|---|
| `radius-sm` | 4px | Badges, input fields |
| `radius-md` | 8px | Cards, buttons |
| `radius-lg` | 12px | Modals, large cards |
| `radius-full` | 9999px | Pills, avatar circles |

### Shadows

Minimal shadow system — investor portal should feel clean, not layered:

| Token | Value | Usage |
|---|---|---|
| `shadow-card` | `0 1px 3px rgba(0,0,0,0.08), 0 1px 2px rgba(0,0,0,0.04)` | Metric cards, run cards |
| `shadow-modal` | `0 20px 60px rgba(0,0,0,0.15)` | Publish confirmation dialog |
| `shadow-topbar` | `0 1px 0 rgba(0,0,0,0.06)` | Top bars (subtle separator) |

### Breakpoints

| Name | Min Width | Tailwind prefix | Design intent |
|---|---|---|---|
| `sm` | 640px | `sm:` | Metric grid switches 1-col → 2-col |
| `md` | 768px | `md:` | Portfolio table vs. card layout boundary |
| `lg` | 1024px | `lg:` | Operator dashboard full table layout |
| `xl` | 1280px | `xl:` | Operator dashboard max content width cap |

Max content width for investor statement: `max-w-3xl` (768px) centered — statements are documents, not dashboards; constrained width improves readability.

Max content width for operator dashboard: `max-w-5xl` (1024px) — tables need breathing room.

---

## Key Interactions

### 1. Publish Confirmation Dialog

**Trigger:** Click "Publish…" button on Run Detail.

**Behavior:**
- Modal overlay fades in (150ms ease-out). Background page dims to `rgba(0,0,0,0.4)`.
- Focus is immediately moved to the dialog (`role="dialog"`, `aria-modal="true"`).
- Focus trap: Tab key cycles only within dialog (Cancel → Confirm → Cancel).
- Escape key closes dialog (same as Cancel — does NOT publish).
- Cancel: dialog fades out, focus returns to "Publish…" button.
- Confirm Publish: button shows spinner + "Publishing…", both buttons disabled, dialog persists until server response.
  - On success: dialog closes, page shows success toast, Publish button replaced by "Published [timestamp]" label.
  - On failure: dialog shows inline error "Something went wrong. Try again.", buttons re-enabled.

**Copy rationale:** Dialog body explicitly states investor count ("23 investors") so Maya has a last-chance sanity check. The word "cannot be undone" is present in every render — not just the first time.

### 2. Validation Error Expansion (Run Detail)

**Trigger:** Click on a failed deal row in the ValidationTable.

**Behavior:**
- Row expands inline (not a modal) to show error detail: field name, expected format, actual value found.
- Expansion animates at 200ms ease-in-out (max-height transition).
- Only one row can be expanded at a time (accordion behavior). Clicking a second row collapses the first.
- Passed rows are not expandable (no affordance shown).

### 3. Magic-Link Form Submission

**Trigger:** Submit email on /portal.

**Behavior:**
- Client-side email format validation before submit. Invalid format: inline error "Please enter a valid email address" (red border on input, error text below). No server call made.
- Valid format submitted: button immediately shows spinner and "Sending…". Input is disabled. No way to re-submit (prevents double-submit and timing analysis).
- Navigation to /portal/check-email happens after server responds (or after 3s timeout — client should not hang indefinitely).
- No error state exposed to user for server failures on this endpoint — if the server is down, the user still sees /portal/check-email. This is intentional (security constraint: cannot distinguish "server error" from "unknown email" to an observer).

### 4. PDF Download

**Trigger:** Click "Download PDF" button on /portal/statement.

**Behavior:**
- Button shows spinner + "Generating…" while server-side PDF generation runs (may take 3–8s).
- On completion: browser native download dialog with filename `K-Street-Q3-2025-David-Chen.pdf`.
- On error: button returns to idle state; a small inline error text appears below: "PDF generation failed. Try again." No toast (toasts are operator-side pattern).
- Button is never disabled between interactions — investor can re-download at will.

### 5. Session Expiry Mid-Session (Investor Portal)

**Trigger:** Investor session token expires while statement page is open (e.g., left tab open overnight).

**Behavior:**
- On next API call (e.g., PDF download attempt), server returns 401.
- Client catches 401, shows a non-blocking banner at top of page: "Your session has expired. [Sign in again]"
- "Sign in again" navigates to /portal (magic-link request) — does NOT redirect automatically without user action. Automatic redirect would lose context and feel alarming.

### 6. Launcher File Picker

**Behavior:**
- "Browse…" button opens OS-native file picker (tkinter `askopenfilename`), filtered to `.xlsx` files.
- Selected path is displayed in a read-only text field, truncated from the left if too long (so filename is always visible): `…/2025/Q3/K-Street-Q3-2025.xlsx`
- "Run Report" button is disabled until both a file and a quarter are selected.
- File selection persists across quarters within the same session (Maya may run multiple quarters in one session).

---

## Accessibility Requirements

### Global Requirements (Both Surfaces)

- **WCAG 2.1 AA conformance** as the minimum target. AA is achievable without design trade-offs for this product.
- Color contrast ratio: minimum 4.5:1 for body text, 3:1 for large text (≥18px bold or ≥24px regular). All status badge text on colored backgrounds must meet this ratio — use white text on `blue-500`, `red-500`, `amber-600` (not amber-500), `green-600`.
- No information conveyed by color alone. Status badges combine color + text label + icon. Validation results combine color + icon + text. Delta indicators combine color + arrow symbol + numeric value.
- All interactive elements are keyboard-navigable in logical DOM order.
- Focus ring: `outline: 2px solid #2D7DD2; outline-offset: 2px;` — never `outline: none` without an equivalent visible replacement.
- Touch targets: minimum 44×44px for all interactive elements on mobile (affects investor portal).

### Operator Surface

- Launcher (tkinter): use system fonts, standard tkinter widget focus behavior. No custom accessibility work needed — system handles it.
- Operator web: all table headers use `<th scope="col">`. Status badges have `aria-label` that includes full status name (not just color). "Publish…" button `aria-label="Publish Q3 2025 reports"` (not just "Publish…").
- Publish confirmation dialog: `role="dialog"`, `aria-modal="true"`, `aria-labelledby` pointing to dialog title. Focus trap while open. Escape closes.
- Progress bars: `role="progressbar"`, `aria-valuenow`, `aria-valuemin`, `aria-valuemax`. If indeterminate: `aria-busy="true"` on the container.

### Investor Portal

- Email input: `<label>` explicitly associated via `for`/`id` (not placeholder-only labeling). Placeholder "you@example.com" supplements the label but does not replace it.
- Error messages: `role="alert"` for inline validation errors (announced immediately by screen readers). `aria-describedby` links input to its error message.
- Statement page: metric cards use `<dl>` / `<dt>` / `<dd>` semantics (definition list) for the key–value pairs (Capital Invested: $2,400,000). This is better than plain `<div>` for screen reader traversal.
- Portfolio table: `<caption>` element ("Portfolio Positions — Q3 2025"). Row headers for deal names using `<th scope="row">`.
- PDF download button: after triggering, `aria-live="polite"` region announces "PDF is generating" and then "PDF downloaded" or "PDF generation failed."
- Session expiry banner: `role="alert"` so screen readers announce it immediately.
- Mobile: all tap targets meet 44px minimum. No hover-only affordances on investor portal (touch primary).

### Copy / Language

- Use plain language throughout. No financial jargon without a tooltip definition on first use (MOIC: show "Multiple on Invested Capital" on hover/focus for first-time visitors).
- Error messages are instructive, not accusatory. "Please enter a valid email address" not "Invalid email."
- Empty and loading states have meaningful text (not just spinners) for screen reader users.

---

## Open Design Questions

1. **Operator authentication:** The current scope does not specify how Maya authenticates to the operator web dashboard. Is it localhost-only (no auth), a shared password, or an SSO login? This affects the top bar design and whether a "Sign out" exists on the operator side.

2. **Quarter selector — data source:** Does the launcher's quarter dropdown derive from the workbook itself (parsed on file selection) or from a hardcoded list of past 8 quarters? If from the workbook, there is a brief parse delay after file selection that needs a loading state.

3. **Multi-run same quarter:** Can Maya run the same quarter twice (e.g., to correct an error after publish)? If yes, what happens to investors who already received links? Does the dashboard show two runs for Q3 2025? The publish confirmation dialog copy and run history table need to handle this case.

4. **PDF generation — server vs. client:** Is the investor statement PDF generated server-side (preferred, ensures consistent rendering) or client-side (print-to-PDF)? Server-side allows progress indication; client-side is a browser print dialog. The current PDF download interaction spec assumes server-side.

5. **Portal branding:** Is "K Street" the public-facing brand shown to investors, or a private internal label? If investors know the fund by a different name, the portal wordmark, email sender name, and PDF filename prefix need parameterization.

6. **MOIC tooltip definition:** Should the investor portal show tooltip definitions for IRR and MOIC on first load (for less financially literate LPs), or assume all investors understand these terms?

7. **Statement — single quarter or cumulative:** Does David's statement show only the current quarter, or does it include a cumulative since-inception view in addition to the quarter-over-quarter delta [US-009]? This significantly changes the data model and layout of the MetricStrip.

---

## Design Risks

1. **Validation error copy is under-specified in the workbook format.** The design assumes errors can be expressed as "Deal name / Field / Sheet / Row." If the Excel parsing layer cannot produce row-level attribution, the error display degrades to deal-level only, which is less useful for Maya. Verify with the technical architecture before finalizing the DealRow error component.

2. **Magic-link timing attack surface.** The "identical response for known/unknown email" requirement means the server response time must also be normalized (known email sends an email; unknown email does not — and sending email is slower). If the client navigates to /check-email only after the server responds, the navigation delay leaks account existence. Mitigation: navigate immediately (or after a fixed 1s delay) client-side, fire the server request in the background. This must be agreed with the backend architecture.

3. **Mobile PDF download UX.** On iOS Safari, server-triggered downloads via `Content-Disposition: attachment` open in a new tab or the Files app depending on OS version. The "Generating…" spinner → browser download flow is well-understood on desktop but inconsistent on mobile. If David frequently accesses the portal on mobile, a fallback "Open PDF in browser tab" option should be available.

4. **Tailwind CSS in the tkinter launcher.** The launcher is a desktop Python app (tkinter) — Tailwind does not apply there. The design token table is for the web surfaces only. The launcher UI uses native tkinter widgets styled with system defaults. There is a visual discontinuity between the launcher and the web dashboard that is acceptable given the different rendering environments, but should be acknowledged to avoid stakeholder surprise.

5. **Operator dashboard security on shared machines.** If the operator dashboard runs on localhost, any other process or user on Maya's machine could access it. The current design has no login gate on the operator side. If Maya's machine is shared or the dashboard is deployed to a non-localhost URL, this is a significant security gap that changes the top bar and onboarding flow.
