"""
FastAPI application entrypoint.

Surfaces:
  /operator/*  — JSON API for the React operator SPA (Bearer key)
  /app/*       — the built React SPA (served from web/dist)
  /auth/*      — magic-link request/verification (Scale investor portal)
  /portal/*    — investor statement view (Scale, session-protected)
  /dashboard/* — legacy server-rendered operator UI (retired once the SPA lands)
"""
from __future__ import annotations

import base64
import secrets as _secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings
from .database import init_db
from .routes import ai, auth, email_delivery, operator, operator_ui, statements

SPA_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """Single shared-credential HTTP Basic Auth over the whole app.

    Enabled only when ``settings.app_password`` is set (i.e. a public deploy);
    local runs leave it unset and are unaffected. ``/health`` stays open so the
    hosting platform's health check still passes. Because Basic Auth credentials
    are cached by the browser per origin, the SPA's same-origin fetches to
    ``/operator/*`` carry them automatically — no frontend change needed.
    """

    def __init__(self, app, username: str, password: str):
        super().__init__(app)
        self._user = username
        self._pass = password

    async def dispatch(self, request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        header = request.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                user, _, pw = base64.b64decode(header[6:]).decode("utf-8").partition(":")
            except Exception:
                user, pw = "", ""
            ok_user = _secrets.compare_digest(user, self._user)
            ok_pass = _secrets.compare_digest(pw, self._pass)
            if ok_user and ok_pass:
                return await call_next(request)
        return Response(
            content="Authentication required.",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="K Street Reporting"'},
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="K Street Capital — Venture Reporting Platform",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

# CORS for the Vite dev server (production is same-origin and needs none).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.spa_dev_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public-deploy gate: added last → runs outermost (before routes). No-op locally
# (app_password unset). See BasicAuthMiddleware above.
if settings.app_password:
    app.add_middleware(
        BasicAuthMiddleware,
        username=settings.app_username,
        password=settings.app_password,
    )

app.mount("/static", StaticFiles(directory="portal/static"), name="static")

# API + Scale-portal routers register BEFORE the SPA catch-all so they are never
# shadowed by it.
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(statements.router, prefix="/portal", tags=["portal"])
app.include_router(operator.router, prefix="/operator", tags=["operator"])
app.include_router(ai.router, prefix="/operator", tags=["operator-api"])
app.include_router(email_delivery.router, prefix="/operator", tags=["operator-email"])
app.include_router(operator_ui.router, prefix="/dashboard", tags=["operator-ui"])


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# Serve the built SPA at /app (only if it has been built).
if SPA_DIST.exists():
    app.mount("/app/assets", StaticFiles(directory=str(SPA_DIST / "assets")), name="spa-assets")

    @app.get("/app")
    @app.get("/app/{path:path}")
    async def spa(path: str = "") -> FileResponse:
        # Client-side routing: always return index.html for non-asset paths.
        return FileResponse(str(SPA_DIST / "index.html"))


@app.get("/")
async def root() -> RedirectResponse:
    # Prefer the new SPA when built; otherwise the legacy dashboard.
    return RedirectResponse(url="/app" if SPA_DIST.exists() else "/dashboard")
