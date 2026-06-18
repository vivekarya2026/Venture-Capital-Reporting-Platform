---
document_type: requirements
version: "1.0.0"
status: draft
created_by: product_manager
project: "kstreet-quarterly-reporting"
scope: MVP
---

# Product Requirements: K Street Quarterly Reporting

## Executive Summary

### Elevator Pitch
A button that turns the syndicate's investment workbook into accurate, branded statements for every investor, where each investor logs in to see only their own.

### Problem Statement
K Street produces investor and portfolio reporting for its syndicate SPVs by hand, pulling numbers out of a workbook into statements one at a time. That is slow, easy to get wrong, and gets worse every quarter as vintages, deals, and investors accumulate. The team wants reporting that is accurate, branded, near-zero-effort to run, and free of per-report cost.

### Target Audience
Primary: the K Street operations associate who owns quarter-end reporting. Secondary: the syndicate's individual investors, who receive and read the statements.

### Unique Value Proposition
This is a reporting layer, not a platform migration. It sits on top of the workbook K Street already maintains and produces vendor-grade statements at zero marginal cost. The full-stack SPV platforms make you move your formation, banking, and admin onto their rails and price reporting into a percentage of capital raised or a monthly fee. This does one job, on the data you already keep.

### Scope
- Type: MVP
- Target Release: hardened tool within 2 to 3 weeks of sign-off; portal as the final milestone
- Built on the working engine delivered in the assessment (Python + WeasyPrint, validated against the source workbook)

---

## The Problem in Depth

**The job to be done.** At quarter-end, convert the current syndicate workbook into a branded statement for every investor and one portfolio-level report, with the numbers correct and the effort close to zero.

**Who feels the pain, concretely.**

The operations associate runs reporting four times a year. Today that means reading a 15-deal, 341-row workbook, computing each investor's pro-rata share of every deal, netting fees, and assembling 81 individual statements. A single mis-keyed share or a stale residual value produces a wrong statement in an investor's inbox, which is the kind of error that erodes trust in a syndicate. The work scales linearly with investors and vintages, so next year is worse.

The investor receives a statement once a quarter. They want to see what they put in, what it is worth now, what came back, and their IRR and MOIC, in a layout they can trust at a glance. They do not want a spreadsheet attachment, and they should never see another investor's position.

**Why now.** The assessment already produced a validated engine that ties to the workbook to the dollar. The remaining work is turning a script into a product an ops person can run unsupervised and an investor can log into. The hard part (correct, reconciled math and branded output) is done; what is left is reliability, safety rails, and access.

> **Assumption**: The workbook remains the system of record and K Street is not switching to a full SPV platform. **If wrong**: the product becomes redundant with the platform's built-in reporting and should not be built. **Confidence**: High, based on the assessment's explicit "practical, low-cost, easy to maintain" framing.

---

## User Personas

### Maya — Operations Associate, owns quarter-end reporting

**Demographics**
- Role: Operations / finance associate at K Street Capital
- Technical comfort: Low. Lives in spreadsheets and email, not a terminal. Has never run a Python script and should not have to.
- Context: Hits the problem at the close of each quarter, under a deadline, often assembling reports late in the day.

**Goals**
- Primary: Produce correct, branded statements for every investor with as few steps as possible.
- Secondary: Be confident the numbers are right before anything reaches an investor.

**Frustrations**
- Manual pro-rata math across 15 deals and 81 investors is slow and error-prone.
- No safety net today: a wrong number is only caught if a human notices it.
- Re-doing the whole set when a single valuation is corrected late.

**Quote**: "I just want to update the workbook, press one thing, and trust that what goes out is right."

**Usage pattern**: Four times a year, quarter-end. Occasional one-off re-runs when a valuation is restated.

### David — Syndicate Investor (angel / LP)

**Demographics**
- Role: Individual angel investor with positions across several deals in the vintage.
- Technical comfort: Medium. Comfortable logging into a web page; uninterested in spreadsheets.
- Context: Checks his position when a statement is published, and around tax time.

**Goals**
- Primary: Understand his capital invested, current value, distributions, IRR, and MOIC at a glance.
- Secondary: Download a clean PDF for his own records.

**Frustrations**
- Generic or spreadsheet-style statements he has to decode.
- Uncertainty about whether the numbers are current and trustworthy.

**Quote**: "Show me what I put in, what it's worth, and what I've gotten back. Cleanly."

**Usage pattern**: A few logins per quarter, spiking right after a statement is published.

> **DECISION POINT — personas.** Two personas for an MVP: the operator who runs it and the investor who reads it. I deliberately left out a fund-admin/accountant reviewer and a K Street partner viewing fund-wide rollups, judging them out of scope for a single-syndicate MVP. Tell me if either belongs in.

---

## Feature Prioritisation (MoSCoW)

### MUST Have — the product fails without these

| Feature | User Value | Complexity | Notes |
|---------|-----------|------------|-------|
| One-action report generation | Maya runs the full set without code | M | Built engine exists; needs a non-terminal trigger (double-click launcher or a hosted "Generate" button) |
| Investor statement PDF | David sees invested, current value, distributions, IRR, MOIC, allocation, holdings | S | Delivered and validated in the assessment |
| Syndicate / portfolio PDF | Portfolio totals, gross IRR/MOIC, DPI, allocation, MOIC by company, holdings | S | Delivered and validated |
| Pro-rata + fee-net math, reconciled | Every statement is correct | M | Engine self-validates against workbook on each run; this is the trust backbone |
| Pre-send validation gate | Maya is warned before wrong data ships | M | If deal IRR/MOIC do not tie, or commitments do not reconcile, block and report which row failed |
| Workbook input contract | Predictable input, loud failures | M | Define required sheets/columns; fail with a plain-English message naming the problem, never a stack trace |
| Investor portal: login + own-statement view | David logs in and sees only his statement | L | The scope-stretcher. Passwordless magic-link; strict per-investor access; download PDF |
| Per-investor access isolation | No investor ever sees another's data | M | Authorization rule; the single highest-risk requirement, flagged to Architect |

### SHOULD Have — strong improvements with workarounds

| Feature | User Value | Complexity | Notes |
|---------|-----------|------------|-------|
| Quarter-over-quarter change | David sees what moved since last statement | M | Requires storing prior runs; high investor value, not required for a first correct statement |
| Run summary / audit log | Maya gets a one-page "what was generated, what was flagged" | S | Trust and traceability |
| Residual-value convention toggle | K Street picks how unrealized value is dated in IRR | S | The modeling quirk found in the assessment; one setting, documented |
| Operator preview before publish | Maya eyeballs a sample before investors get access | S | Cheap confidence step |

### COULD Have — delighters

| Feature | User Value | Complexity | Notes |
|---------|-----------|------------|-------|
| Auto-email notification on publish | David is told a new statement is live | S | Touches credentials; ships after supervised runs |
| Multiple vintages in one portal | Investors across vintages see everything | L | Real once K Street runs more than the 2022 vintage |
| Capital-call / distribution notices | Beyond quarterly reporting | L | Different job; revisit post-MVP |
| Operator-themeable branding | Adjust colors/logo without code | M | Branding is locked for MVP |

### WON'T Have (this release)

| Feature | Reason for Exclusion | Reconsider When |
|---------|---------------------|-----------------|
| SPV formation / banking / K-1s | This is a reporting layer, not a platform; that is the positioning | Never, by design; that is what Sydecar/Carta/Allocations are for |
| Editing data inside the product | Workbook stays the system of record; editing invites divergence | A move off the workbook is decided |
| Real-time valuations / market data feeds | Angel positions are valued at events, not continuously | Holdings include publicly marked assets |
| Multi-syndicate / white-label for other firms | MVP is K Street's own use | A commercial version is on the table |
| Mobile-native app | A responsive portal covers the read-a-statement job | Investor demand for an app is shown |
| Role-based admin with multiple operator seats | One operator (Maya) for MVP | A second operator or a reviewer role is needed |

> **DECISION POINT — priorities.** The one I most want your read on: the portal is marked MUST because you chose self-serve delivery, but it is also the only L-complexity, security-heavy item, and it is what separates a 1-week harden from a 3-week build. Two honest paths: (A) keep the portal as the MVP's defining feature and accept the longer timeline and the security work; (B) ship the hardened generator first with PDFs to a secure shared folder, and treat the portal as a fast-follow. I lean B for getting correct statements out the door soonest, but A is defensible if the investor experience is the whole point of calling this a product. Your call.

---

## User Stories

### MUST Have

## US-001: One-action report generation

**As a** operations associate (Maya),
**I want to** generate the full set of investor and syndicate reports without writing or running code,
**So that** I can produce quarter-end reporting on my own, on deadline.

### Acceptance criteria
**Happy path:**
- Given an updated, valid workbook, when Maya triggers generation (one click in the launcher or the hosted UI), then all investor PDFs and the syndicate PDF are produced and she sees a success summary with counts.

**Edge cases:**
- Given a workbook missing a required sheet or column, when Maya triggers generation, then nothing is produced and she sees a plain-English message naming the missing item.
- Given a mid-run failure on one investor, when generation continues, then the run completes the rest and the summary lists which investor failed and why.

**Out of scope:**
- Scheduling/automation (COULD), editing data in-product (WON'T).

### Technical notes
- Wraps the existing engine; trigger must not require a terminal for Maya.

### Security considerations
- Generated PDFs contain investor PII and financials; output location must not be world-readable.

**Priority**: MUST | **Complexity**: M | **Dependencies**: US-005 (input contract), US-004 (validation)

## US-002: Investor performance statement

**As a** syndicate investor (David),
**I want to** see my capital invested, current value, distributions, IRR, and MOIC with my holdings and allocation,
**So that** I understand my position at a glance and trust it.

### Acceptance criteria
**Happy path:**
- Given David's commitments, when his statement is generated, then it shows paid-in capital (incl. fees), current value, distributions, net IRR, net MOIC, an allocation chart, and a per-holding table, all net of deal fees and tied to the workbook.

**Edge cases:**
- Given an investor marked inactive/dropped but holding capital, when generated, then they still receive a statement.
- Given an investor with a single holding, when generated, then the allocation chart and table render correctly (no divide-by-zero, no empty chart).

**Out of scope:**
- Quarter-over-quarter deltas (SHOULD, US-009).

### Technical notes
- Delivered in the assessment; carry forward unchanged.

### Security considerations
- Statement is per-investor; must only ever contain that investor's data.

**Priority**: MUST | **Complexity**: S | **Dependencies**: US-003 (math)

## US-003: Reconciled pro-rata, fee-net math

**As a** operations associate,
**I want** every figure computed pro-rata and reconciled to the workbook automatically,
**So that** I never ship a number I cannot stand behind.

**Done when:**
- Each investor's deal share equals commitment ÷ total deal size, verified against the workbook's % of Entity column.
- All 15 deal-level IRRs and MOICs recomputed from raw cash flows tie to the workbook's stored values.
- Sum of investor commitments reconciles to each deal's total to the dollar.
- Investor figures are net of deal fees; deal/portfolio figures are gross.

**Priority**: MUST | **Complexity**: M

## US-004: Pre-send validation gate

**As a** operations associate,
**I want** the system to block and tell me when the data does not reconcile,
**So that** wrong statements never reach investors.

### Acceptance criteria
**Happy path:**
- Given a workbook that reconciles, when Maya generates, then validation passes silently and generation proceeds.

**Edge cases:**
- Given a deal whose recomputed IRR/MOIC does not match the workbook, when Maya generates, then the run halts and reports the specific deal and the mismatch.
- Given investor commitments that do not sum to a deal total, when Maya generates, then the run halts and names the deal and the gap.

**Out of scope:**
- Auto-correcting the data; the product reports, the human fixes the workbook.

### Security considerations
- Validation output may show figures; keep it operator-only, never in an investor view.

**Priority**: MUST | **Complexity**: M | **Dependencies**: US-003

## US-005: Workbook input contract

**As a** operations associate,
**I want** clear rules for what the workbook must contain and a readable error when it does not,
**So that** I can fix the input myself without engineering help.

**Done when:**
- Required sheets and columns are documented in the runbook.
- A missing or renamed required column produces a plain-English message naming it, not a stack trace.
- Extra columns or reordered columns (within the documented contract) do not break the run.

**Priority**: MUST | **Complexity**: M

## US-006: Investor portal login and own-statement view

**As a** syndicate investor (David),
**I want to** log in and see and download only my own statement,
**So that** I can access my reporting securely without an emailed attachment.

### Acceptance criteria
**Happy path:**
- Given a published quarter, when David requests access with his registered email, then he receives a one-time magic link and, after clicking, sees only his statement with a download button.

**Edge cases:**
- Given an email not on the investor list, when access is requested, then no link is sent and no information about who is or is not an investor is revealed.
- Given an expired or reused magic link, when David clicks it, then access is denied and he can request a fresh link.

**Out of scope:**
- Passwords/accounts (magic-link only for MVP), multi-vintage view (COULD).

### Technical notes
- Passwordless by design to keep credential surface minimal. Hosting and auth flagged to Architect.

### Security considerations
- The single highest-risk requirement; see SEC-PM-001/002/003.

**Priority**: MUST | **Complexity**: L | **Dependencies**: US-007

## US-007: Per-investor access isolation

**As a** K Street operator,
**I want** strict guarantees that no investor can reach another's statement,
**So that** the syndicate never has a data-leak incident.

**Done when:**
- A logged-in investor can retrieve only documents tied to their identity, enforced server-side.
- Direct-URL guessing of another investor's document is denied.
- Access checks are covered by automated tests.

**Priority**: MUST | **Complexity**: M | **Dependencies**: US-006

### SHOULD Have

## US-008: Run summary and audit log
Maya gets a one-page summary after each run: counts generated, anything flagged, timestamp, workbook version used.
**Done when:** every run writes a summary; flagged items are listed with the reason.
**Priority**: SHOULD | **Complexity**: S

## US-009: Quarter-over-quarter change
David's statement shows what moved since the prior published quarter (value, distributions, IRR/MOIC).
**Done when:** prior runs are stored; deltas render when a prior quarter exists; first-ever statement shows no deltas gracefully.
**Priority**: SHOULD | **Complexity**: M | **Dependencies**: US-002

## US-010: Residual-value convention toggle
K Street chooses how unrealized residual value is dated in the IRR calculation, in one documented setting.
**Done when:** a single config controls the convention; the choice is stated in each report's methodology footnote.
**Priority**: SHOULD | **Complexity**: S

## US-011: Operator preview before publish
Maya previews a sample statement and the syndicate report before investors get access.
**Done when:** generation has a preview state separate from publish; investors cannot access until Maya publishes.
**Priority**: SHOULD | **Complexity**: S | **Dependencies**: US-001, US-006

---

## Key User Flows

### Flow 1 — Operator quarter-end run

```
┌──────────────────────────────────────────────────────────────┐
│  K STREET · Quarterly Reporting                  [Maya]        │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│   1. Drop in / point to the updated workbook                 │
│      ┌────────────────────────────────────────┐             │
│      │  KSC - Performance Reporting.xlsx   ✔   │             │
│      └────────────────────────────────────────┘             │
│                                                              │
│   2. ┌─────────────────────┐                                 │
│      │   Generate Reports  │                                 │
│      └─────────────────────┘                                 │
│                                                              │
│   3. Validation                                              │
│      ✔ 15/15 deals tie to workbook                           │
│      ✔ Commitments reconcile on all deals                    │
│      (or)  ✕ PCF-1 MOIC mismatch — fix workbook row, re-run  │
│                                                              │
│   4. Result: 81 investor statements + 1 syndicate report     │
│      [ Preview sample ]      [ Publish to portal ]           │
└──────────────────────────────────────────────────────────────┘
```

Flow: Point to workbook → Generate → Validation gate (pass or blocked with reason) → Preview → Publish.
Decision points: validation pass/fail (fail returns Maya to the workbook); preview-then-publish (publish is the irreversible step that grants investor access).

### Flow 2 — Investor views statement

```
┌──────────────────────────────────────────────────────────────┐
│  K STREET CAPITAL                                             │
├──────────────────────────────────────────────────────────────┤
│   Enter your email to access your statement                  │
│   ┌────────────────────────────┐  ┌──────────────────┐       │
│   │ david@...                  │  │  Send my link    │       │
│   └────────────────────────────┘  └──────────────────┘       │
│                                                              │
│   → one-time link by email → click →                         │
├──────────────────────────────────────────────────────────────┤
│   Your Statement · 2022 Vintage · as of Dec 31, 2025         │
│   Invested $62,190   Value $60,561   IRR 11.6%   MOIC 1.47x   │
│   [ Download PDF ]                                            │
└──────────────────────────────────────────────────────────────┘
```

Flow: Enter email → receive magic link → click → see own statement → download.
Decision points: email recognized or not (unrecognized reveals nothing); link valid or expired (expired offers a fresh request).

---

## Success Metrics

### Primary metrics (North Star)
| Metric | Target | How we measure |
|--------|--------|----------------|
| Time to produce a full quarter's reporting | Under 15 minutes operator time, from updated workbook to published | Operator-timed dry run vs. the manual baseline |
| Reporting accuracy | Zero investor statements with reconciliation errors at publish | Validation gate blocks 100% of non-reconciling runs; post-publish error count |

### Secondary metrics (health indicators)
| Metric | Target | Why it matters |
|--------|--------|----------------|
| Operator runs unassisted | Maya completes a quarter with no engineering help | Proves the non-technical goal is met |
| Investor access success | 95%+ of investors who request a link reach their statement on first try | Portal usability and trust |
| Validation catch rate | Every seeded data error is caught before publish in testing | The trust backbone actually works |

### Metrics we're NOT optimizing for (yet)
| Metric | Reason |
|--------|--------|
| Investor logins / engagement frequency | A statement is a low-frequency read, not an engagement product |
| Number of vintages supported | MVP is the single 2022 vintage |

---

## Open Questions

| Question | Impact | Owner | Status |
|----------|--------|-------|--------|
| Portal MUST now, or PDFs-to-folder first with portal as fast-follow? | Sets timeline (1 wk vs 3 wk) and security scope | Vivek + K Street | Open — see MoSCoW decision point |
| Where is the portal hosted, and who pays? | Architecture + ongoing cost | Architect | Open |
| Is the investor's email the right identity key, or is there an investor ID? | Drives access isolation design | Architect + K Street | Open |
| Default residual-value convention: match workbook, or redate to year-end? | Changes reported IRRs (e.g. PCF-1: 32.2% vs 45.0%) | K Street | Open |
| Are inactive/dropped investors in scope for portal access, or PDF-only? | Access list composition | K Street | Assumed: yes, they hold capital |

---

## Security Considerations Summary

| ID | Category | Consideration | Owner |
|----|----------|---------------|-------|
| SEC-PM-001 | authorization | An investor must reach only their own statement; enforce server-side, test direct-URL access | architect |
| SEC-PM-002 | authentication | Passwordless magic-link: single-use, short-lived, no account enumeration on unknown emails | architect |
| SEC-PM-003 | data_protection | Statements contain financial PII; encrypt at rest and in transit, no world-readable output paths | architect |
| SEC-PM-004 | data_protection | Generated PDFs and stored prior-quarter data are sensitive; define retention and access | architect |
| SEC-PM-005 | compliance | Statements carry confidentiality/non-offer language; confirm disclaimer wording with K Street counsel | K Street |
| SEC-PM-006 | authorization | Operator (publish) vs investor (read-own) capabilities are distinct; no investor path to operator functions | architect |

---

## Appendix: Competitive Analysis

The reporting need sits inside a market of full-stack SPV platforms. They are the alternative K Street would reach for if it abandoned the workbook, so they define the positioning.

| Product | What they do well | Where they fall short for this need | Pricing model | Target user |
|---------|-------------------|-------------------------------------|---------------|-------------|
| AngelList | Largest LP network, simple single-deal SPVs | Reporting is deal-by-deal, fragmented once activity scales across a portfolio; charges platform carry | Setup fee + platform carry | First-time and angel syndicate leads |
| Sydecar | Fast, clean, compliant SPV formation and admin | Built for formation/admin; reporting is a bundled feature, not the focus; requires moving onto their rails | Flat ~2% of capital raised (min ~$4.5k) | US-based investor-led SPV managers |
| Carta | Enterprise-grade reporting and cap-table integration | Heavy and pricey for a lean syndicate; SPV reporting is an extension of a much larger system | Custom quote, not public | Managers already in the Carta ecosystem |
| Allocations | Full-stack automation, white-label investor portals, AI workflows | Whole-platform commitment; reporting comes with formation, banking, KYC you may not need | Monthly platform fee | Emerging managers wanting end-to-end |

**Positioning statement.** We are different because we are a reporting layer, not a platform. K Street keeps its workbook as the system of record and gets vendor-quality investor and portfolio reporting at zero marginal cost, without migrating formation, banking, and admin onto someone else's rails or paying a percentage of capital raised. The full-stack platforms win when a firm wants to run everything in one place; this wins when a firm wants correct, branded reporting on the data it already keeps.

> **Assumption**: K Street values keeping the workbook and avoiding platform lock-in over the convenience of an all-in-one. **If wrong**: the right answer is to adopt one of the platforms above, not build this. **Confidence**: High, per the assessment brief.
