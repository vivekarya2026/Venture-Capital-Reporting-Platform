---
document_type: decision_log
project: kstreet-quarterly-reporting
---

# Decision Log

Append entries here whenever a significant product, design, or architecture decision is made or changed.

---

## DL-001 — Full portal in MVP scope

**Date**: 2025-06-16
**Decision**: Include the investor portal (magic-link auth, per-investor statement view) in the MVP, not as a fast-follow.
**Options considered**:
  - A: Portal in MVP (chosen)
  - B: Hardened generator first → portal as fast-follow
**Rationale**: The investor self-serve experience was identified as the defining value proposition. Shipping PDFs to a folder first would require a separate delivery mechanism and wouldn't deliver the product's core promise.
**Impact**: 3-week timeline instead of 1 week for the generator alone. Security architecture required in week 1.

---

## DL-002 — Greenfield build; no existing engine code

**Date**: 2025-06-16
**Decision**: Build from scratch. The PRD's reference to a "working engine delivered in the assessment" referred to validated math/approach, not runnable code.
**Impact**: Week 1 must deliver the engine, not just harden an existing one.

---

## DL-003 — SQLite for local dev → PostgreSQL for production

**Date**: 2025-06-16
**Decision**: Use SQLite + aiosqlite for local development and Maya's local runs. PostgreSQL for production portal deployment.
**Rationale**: SQLite requires zero setup for a local-first tool. The SQLAlchemy abstraction makes migration transparent.
**Impact**: DATABASE_URL in .env controls which engine is used. No code changes required to switch.

---

## DL-004 — Server-side HTML (Jinja2), no SPA

**Date**: 2025-06-16
**Decision**: Portal frontend is rendered server-side via Jinja2. No React/Vue/Svelte.
**Rationale**: The investor portal is read-only (one screen: statement view). A full SPA adds build complexity for no user-facing benefit. Server-side HTML is simpler to secure (no CORS surface, no API key in frontend code).

---

## DL-005 — Resend for magic-link email delivery

**Date**: 2025-06-16
**Decision**: Use Resend as the transactional email provider.
**Rationale**: Free tier covers the quarterly email volume (~81 investors × 4 quarters = ~324 emails/year). Simple Python SDK. No SMTP credentials to manage.
**Alternatives**: SendGrid (more complex), AWS SES (requires domain verification setup), self-hosted SMTP (maintenance burden).

---

## DL-006 — Render.com for portal hosting

**Date**: 2025-06-16
**Decision**: Deploy portal on Render.com.
**Rationale**: ~$15-20/mo for the needed tier. Zero-config HTTPS. PostgreSQL add-on available. No DevOps overhead.
**Alternatives**: Heroku (similar cost, more legacy), AWS (powerful but overkill for ~81 users), Fly.io (suitable alternative).

---

*Add new entries above this line.*
