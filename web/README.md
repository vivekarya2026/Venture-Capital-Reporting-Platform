# K Street Capital — Operator SPA

The operator-facing single-page app for the K Street Capital Venture Reporting
Platform. React + Vite + TypeScript, Tailwind CSS (token-driven), no UI or chart
libraries. The FastAPI backend serves the built bundle from `web/dist` at `/app`.

## Workflow

The app mirrors the operator mental model: **get data → check it → send**.

1. **Data** — upload the quarter workbook (`.xlsx`), confirm column mappings if
   needed, and load it cleanly.
2. **Review** — inspect reconciliation flags and preview an investor statement.
3. **Generate** — batch-generate all statements, download the zip, and email
   investors.
4. **Settings** — configure the LLM provider and your operator key.

## Auth

Every API call sends `Authorization: Bearer <operatorKey>`. The key is entered on
first launch and stored in `localStorage` under `ksc_operator_key`. Change it any
time from **Settings**.

## Run

Prerequisites: Node 18+ and the FastAPI backend.

### Development

```bash
# 1. Start the FastAPI backend (from the repo root) on port 8000
uvicorn portal.main:app --reload --port 8000

# 2. Start the Vite dev server (from web/)
cd web
npm install
npm run dev
```

The dev server runs on http://localhost:5173 and proxies `/operator` and
`/health` to `http://localhost:8000`. Open the app at
http://localhost:5173/app/.

### Production build

```bash
cd web
npm install
npm run build
```

This emits the bundle to `web/dist` (with base path `/app/`). The FastAPI app
mounts `web/dist` at `/app`, so once built the app is available at
`http://localhost:8000/app`.

## Tech notes

- **Routing**: React Router with `basename="/app"`.
- **Styling**: Tailwind v3 reading CSS custom-property tokens from
  `src/styles/tokens.css`.
- **Motion**: CSS transitions/keyframes only, all wrapped in
  `prefers-reduced-motion`.
- **Charts**: hand-rolled inline SVG donut with a data-table fallback.
- **Dependencies**: react, react-dom, react-router-dom (runtime) and vite,
  @vitejs/plugin-react, typescript, tailwindcss, postcss, autoprefixer plus React
  type packages (dev). Nothing else.
