# Venture Reporting Platform

Turns the syndicate workbook into accurate, branded investor and syndicate PDFs in
minutes, with a local LLM writing the narrative and explaining reconciliation gaps.
Runs entirely on one machine for near-zero cost; the AI provider is swappable to
OpenAI / Anthropic / Google by a settings change, no code or redeploy.

---

## What this does (MVP: ops generates and sends)

1. **Data** — upload the `.xlsx` workbook; if the headers don't match, a local LLM
   proposes a column mapping you confirm.
2. **Review** — reconciliation runs automatically (our recomputed IRR/MOIC vs the
   sheet's), flagging gaps with a plain-English LLM explanation; preview any
   investor's report (numbers + allocation charts + narrative) before committing.
3. **Generate** — produce all 81 investor PDFs + 1 syndicate PDF in one action,
   download as a zip, or send each report to its investor by email
   (confirm-before-send).

The financial math is **owned and recomputed** (true XIRR from the dated yearly
cash flows, straight proration `commitment ÷ company total`, MOIC), not trusted from
the sheet. The investor self-serve **magic-link portal is kept as a Scale-layer
feature** (`/auth`, `/portal`), not the MVP path.

---

## Architecture

```
K Street/
├── engine/                  # Pure-Python numbers spine (no network, no WeasyPrint to import)
│   ├── workbook.py          # Ingest: real-workbook contract, year-block detection, messy-value flagging
│   ├── calculator.py        # True XIRR, straight proration, MOIC, allocation by industry/stage
│   ├── validator.py         # Advisory reconciliation (flags, never blocks)
│   ├── charts.py            # matplotlib (Agg) allocation charts → PNG data-URI + table fallback
│   ├── renderer.py          # WeasyPrint HTML → PDF (narrative + charts injected)
│   ├── brand.py             # PDF brand tokens (mirror of web tokens) + chart palette
│   └── templates/           # Jinja2 PDF templates (lime/paper re-skin)
├── portal/                  # FastAPI service
│   ├── main.py              # App: serves the SPA at /app, JSON API at /operator, Scale portal at /auth,/portal
│   ├── llm/                 # LLMProvider adapter (local LM Studio / OpenAI / Anthropic / Google)
│   │   ├── features.py      # 5 features: narrate, syndicate, reconcile-explain, Q&A, report-builder
│   │   ├── fallback.py      # Deterministic templated summaries when no LLM is reachable
│   │   └── universal-llm-system-prompt.md   # The one system prompt all features share
│   ├── routes/ai.py         # JSON API the React SPA consumes
│   ├── routes/email_delivery.py  # Upload email sheet → preview → confirm → send → retry
│   ├── batch_service.py     # Batch → narrate → render → zip (durable BatchJob progress)
│   ├── crypto.py            # Fernet encryption for the LLM key / SMTP password at rest
│   └── models.py            # SQLAlchemy ORM
├── web/                     # React + Vite + TypeScript operator SPA (built to web/dist, served at /app)
├── tests/                   # pytest (49 tests)
└── project-documentation/   # PRD, design brief, architecture
```

---

## Setup

Prerequisites: Python 3.11+, Node 18+ (for the SPA), and **WeasyPrint's native libs**
(`brew install pango` on macOS).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill SECRET_KEY, OPERATOR_API_KEY, ENCRYPTION_KEY (Fernet); LLM defaults to local
```

Generate keys:
```bash
python -c "import secrets; print(secrets.token_hex(32))"                       # SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"                    # OPERATOR_API_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # ENCRYPTION_KEY
```

Build the SPA:
```bash
cd web && npm install && npm run build && cd ..
```

---

## Running

```bash
# macOS: WeasyPrint needs the Homebrew libs on the dynamic-load path.
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib uvicorn portal.main:app --reload
# Operator SPA:  http://localhost:8000/app    (opens directly — no key prompt)
# JSON API:      http://localhost:8000/operator/...   (no auth — local single-operator tool)
```

The SPA opens straight to the **Dashboard** — operator auth was removed (this is a
local single-operator tool; the operator API is unauthenticated — do not expose it
publicly without re-adding the Bearer check). The app is organized as a left sidebar:
**Dashboard · Data · Reporting · Chat · Research · Settings**, where **Reporting** holds
**Investor report · Syndicate report · Mass mailing** tabs and **Chat** answers about a
selected investor's report or the whole portfolio. For the AI features, run a local
model in **LM Studio** at `http://localhost:1234` (default; set `LLM_API_KEY` if your
server requires a key), or switch provider in **Settings → Test connection**. With no
model reachable, every report still generates — the narrative falls back to a
deterministic summary.

SPA dev server (hot reload, proxies `/operator` to `:8000`):
```bash
cd web && npm run dev   # http://localhost:5173/app
```

Headless one-shot (no UI):
```python
from engine import run
res = run("KSC_workbook.xlsx", "output/", quarter_label="Q2 2026")  # residual_convention="year_end" (default)
print(res.summary.to_plain_english())   # counts + reconciliation flags + review flags
```

---

## Deploy (cloud)

Ships with a production `Dockerfile` (multi-stage: builds the SPA, then a Python
image carrying WeasyPrint's Pango/Cairo libs — no DYLD dance on Linux) and a
Render Blueprint (`render.yaml`).

**Set a password before exposing it publicly.** The operator API is otherwise
unauthenticated. Setting `APP_PASSWORD` turns on an HTTP Basic Auth gate over the
whole app (every route except `/health`); the browser then carries the credential
to the SPA and operator API automatically, so no frontend change is needed.
Username defaults to `operator` (override with `APP_USERNAME`).

One-click on **Render**:
1. Dashboard → **New + → Blueprint** → connect this repo (Render reads `render.yaml`).
2. Enter the two prompted secrets (kept out of the repo):
   - `ENCRYPTION_KEY` — a Fernet key:
     `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   - `APP_PASSWORD` — the password you'll log in with.

   (`SECRET_KEY` and `OPERATOR_API_KEY` are auto-generated by the blueprint.)
3. **Apply** → live at `https://<name>.onrender.com/app`.

Run the image anywhere:
```bash
docker build -t kstreet .
docker run -p 8000:8000 \
  -e SECRET_KEY=dev -e OPERATOR_API_KEY=dev \
  -e ENCRYPTION_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')" \
  -e APP_PASSWORD=changeme kstreet
# → http://localhost:8000/app   (Basic Auth: operator / changeme)
```

Notes: the free tier has no persistent disk, so the SQLite DB and generated PDFs
reset on restart (stateless demo). With no LLM reachable, narratives fall back to
the deterministic summary; set a provider in **Settings** to enable AI.

---

## Tests

```bash
pytest -q            # 49 tests: ingest, XIRR/exits/proration, advisory reconciliation, charts, column mapping, auth
```

---

## The workbook

Two sheets (case-sensitive): **`IRR by Investment`** (deal sheet — headers on row 4,
a yearly cash-flow block, stage/industry/SPV/status/IRR/MOIC) and
**`Investments by Investor`** (investor sheet — headers on row 1, no email column,
messy multi-values like `Inactive_Dropped,Active` are stored and flagged, not
crashed). Columns are matched by alias; a non-matching workbook is auto-mapped by
the LLM and confirmed by the operator. A missing required field gives a
plain-English error, never a stack trace.

---

## Reconciliation & the residual convention

We recompute IRR from each company's dated yearly cash flows. Unrealized (Active)
deals are sensitive to how the residual value is dated: the default `year_end`
convention adds it to the final year (and tends to read higher than the source
sheet, which dates it to the valuation date — e.g. PCF-1 reads 45.0% vs the sheet's
32.2%). Those gaps surface as **`info`** flags with an LLM explanation; switch the
convention to `as_of` to reconcile. Realized exits and all MOIC figures reconcile to
the sheet exactly.

---

## Notes

- **Local-first AI, zero egress by default.** The LLM key (and SMTP password) are
  Fernet-encrypted at rest and never written into a response, log, or report.
- **Web research (Tavily), opt-in.** Set a Tavily key in **Settings** (or `TAVILY_API_KEY`)
  to enable the **Research** tool, web-grounded chat (the "Use web" toggle), and optional
  market context in narratives. With no key set there is no outbound web access — the
  local-first default holds. The Tavily key is Fernet-encrypted at rest like the LLM key
  and never returned to the client. Research/chat queries leave the machine only when used.
- **Operator dashboard.** The SPA lands on `/app` → **Dashboard**: portfolio KPIs,
  reconciliation status, allocation charts, and one-click **Download syndicate report**
  (`POST /operator/render/syndicate`, also on the Generate screen).
- **Additive schema migration.** `init_db` runs `create_all` then guards an additive
  `ALTER TABLE` for new columns (e.g. `llm_configs.tavily_encrypted_key`) — idempotent and
  safe on SQLite. On a dev box you can instead delete `kstreet.db` for a fresh schema.
- **Scale layer (not MVP):** the investor magic-link portal (`/auth`, `/portal`) and
  multi-vintage are switches on the same spine — kept in place, not the MVP path.
- On non-macOS, set the equivalent library path for WeasyPrint (`LD_LIBRARY_PATH`).
