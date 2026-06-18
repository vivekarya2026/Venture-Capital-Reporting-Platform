"""
Operator web dashboard (HTML) — Maya's zero-terminal workflow.

Flow: log in (operator key) → upload workbook + quarter label → Generate →
validation gate → preview sample PDFs → Publish.

Auth is a signed session cookie (mirrors the investor pattern in routes/auth.py),
distinct from the investor session and from the JSON API's Bearer token. The
key is entered once on the login page and never exposed to client JavaScript.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from engine import column_mapper, workbook

from ..config import settings
from ..database import get_db
from ..models import AuditLog, Investor, Quarter, Statement
from ..services import analyze_workbook, perform_generate, perform_publish

# Form-field sheet keys ↔ engine sheet names (avoid spaces/% in form field names)
_SHEET_KEYS = {"deal": workbook.DEAL_SHEET, "investor": workbook.INVESTOR_SHEET}
_SHEET_FIELD_LISTS = {
    "deal": list(column_mapper.DEAL_FIELD_DESCRIPTIONS),
    "investor": list(column_mapper.INVESTOR_FIELD_DESCRIPTIONS),
}


def _uploads_dir() -> Path:
    return (Path(settings.output_dir) / "_uploads").resolve()


def _safe_upload_path(raw: str) -> Path:
    """Resolve a posted upload path and confirm it stays inside output/_uploads."""
    p = Path(raw).resolve()
    base = _uploads_dir()
    if os.path.commonpath([str(p), str(base)]) != str(base) or not p.is_file():
        raise HTTPException(status_code=400, detail="Invalid workbook reference.")
    return p

router = APIRouter()
templates = Jinja2Templates(directory="portal/templates")

_op_signer = URLSafeTimedSerializer(settings.secret_key)
OPERATOR_COOKIE = "ksc_operator"
OPERATOR_MAX_AGE = 60 * 60 * 8  # 8 hours


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def get_operator_session(request: Request) -> dict | None:
    cookie = request.cookies.get(OPERATOR_COOKIE)
    if not cookie:
        return None
    try:
        return _op_signer.loads(cookie, max_age=OPERATOR_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None


def _require_operator_ui(request: Request) -> dict:
    session = get_operator_session(request)
    if not session:
        # Mirror statements.py: a 302 with Location redirects unauthenticated users.
        raise HTTPException(status_code=302, headers={"Location": "/dashboard/login"})
    return session


async def _latest_quarter_label(db: AsyncSession) -> str | None:
    res = await db.execute(select(Quarter).order_by(Quarter.created_at.desc()).limit(1))
    q = res.scalar_one_or_none()
    return q.label if q else None


# ---------------------------------------------------------------------------
# Login / logout
# ---------------------------------------------------------------------------

@router.get("/login", response_class=HTMLResponse)
async def login_form(request: Request) -> Response:
    if get_operator_session(request):
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse(request, "operator/login.html", {"error": None})


@router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, api_key: str = Form(...)) -> Response:
    if api_key.strip() != settings.operator_api_key:
        return templates.TemplateResponse(
            request,
            "operator/login.html",
            {"error": "That operator key was not recognized."},
            status_code=401,
        )
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(
        key=OPERATOR_COOKIE,
        value=_op_signer.dumps({"operator": True}),
        max_age=OPERATOR_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,  # set True behind HTTPS in production
    )
    return response


@router.get("/logout")
async def logout() -> Response:
    response = RedirectResponse(url="/dashboard/login", status_code=302)
    response.delete_cookie(OPERATOR_COOKIE)
    return response


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

async def _render_dashboard(
    request: Request, db: AsyncSession, *, error: str | None = None
) -> Response:
    quarters = (
        await db.execute(select(Quarter).order_by(Quarter.created_at.desc()))
    ).scalars().all()
    runs = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.action.in_(["generate", "publish"]))
            .order_by(AuditLog.created_at.desc())
            .limit(15)
        )
    ).scalars().all()
    return templates.TemplateResponse(
        request,
        "operator/dashboard.html",
        {
            "quarters": quarters,
            "runs": runs,
            "error": error,
            "current_quarter": quarters[0].label if quarters else None,
            "llm_base_url_default": settings.llm_base_url,
            "llm_model_default": settings.llm_model,
            "llm_key_set": bool(settings.llm_api_key),
        },
    )


@router.get("", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _render_dashboard(request, db)


async def _render_failure(request, db, *, error, quarter_label, validation_failures=None) -> Response:
    return templates.TemplateResponse(
        request,
        "operator/run_detail.html",
        {
            "failed": True,
            "error": error,
            "validation_failures": validation_failures or [],
            "quarter_label": quarter_label,
            "current_quarter": await _latest_quarter_label(db),
        },
        status_code=422,
    )


async def _generate_and_respond(request, db, *, dest, quarter_label, as_of_date, **mapping) -> Response:
    try:
        quarter, result = await perform_generate(
            db, workbook_path=str(dest), quarter_label=quarter_label,
            as_of_date=as_of_date, **mapping,
        )
    except HTTPException as exc:
        return await _render_dashboard(request, db, error=str(exc.detail))
    if quarter is None:
        return await _render_failure(
            request, db, error=result.error, quarter_label=quarter_label,
            validation_failures=result.summary.validation_failures,
        )
    return RedirectResponse(url=f"/dashboard/run/{quarter.id}", status_code=303)


@router.post("/generate", response_class=HTMLResponse)
async def dashboard_generate(
    request: Request,
    _session: dict = Depends(_require_operator_ui),
    upload: UploadFile = File(...),
    quarter_label: str = Form(...),
    as_of_date: str = Form(...),
    base_url: str = Form(""),
    api_key: str = Form(""),
    mapping_model: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> Response:
    # Persist the upload to a known location for the engine to read.
    uploads_dir = _uploads_dir()
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(upload.filename or "workbook.xlsx").name
    dest = uploads_dir / f"{secrets.token_hex(4)}_{safe_name}"
    dest.write_bytes(await upload.read())

    quarter_label = quarter_label.strip()
    as_of_date = as_of_date.strip()
    key = api_key.strip() or settings.llm_api_key
    url = base_url.strip() or None  # None → analyze falls back to settings.llm_base_url
    model = mapping_model.strip() or settings.llm_model

    # Decide: parse as-is, auto-map (confirm first), or surface a clear error.
    analysis = await analyze_workbook(str(dest), api_key=key, base_url=url, model=model)

    if analysis.status == "unmappable":
        return await _render_failure(request, db, error=analysis.error, quarter_label=quarter_label)

    if analysis.status == "needs_confirmation":
        return templates.TemplateResponse(
            request,
            "operator/confirm_mapping.html",
            {
                "workbook_path": str(dest),
                "quarter_label": quarter_label,
                "as_of_date": as_of_date,
                "model": model,
                "proposals": [_proposal_view(p) for p in analysis.proposals],
                "sheet_keys": ",".join(_proposal_view(p)["key"] for p in analysis.proposals),
                "current_quarter": await _latest_quarter_label(db),
            },
        )

    # status == "ready" — headers match exactly; generate now (no LLM, no confirm).
    return await _generate_and_respond(
        request, db, dest=dest, quarter_label=quarter_label, as_of_date=as_of_date
    )


def _proposal_view(p) -> dict:
    """Shape a service SheetProposal for the confirm template (adds a form key)."""
    key = "deal" if p.sheet_name == workbook.DEAL_SHEET else "investor"
    return {
        "key": key,
        "sheet_name": p.sheet_name,
        "header_row_index": p.header_row_index,
        "columns": p.columns,  # list of (col_index, header_text)
        "fields": [
            {
                "name": f,
                "index": i,
                "proposed": p.proposed[f],
                "confidence": p.confidence[f],
                "low": p.proposed[f] < 0 or p.confidence[f] < 0.5,
            }
            for i, f in enumerate(p.required_fields)
        ],
    }


@router.post("/generate/confirm", response_class=HTMLResponse)
async def dashboard_generate_confirm(
    request: Request,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Apply the operator-confirmed column mapping and generate (no LLM here)."""
    form = await request.form()
    dest = _safe_upload_path(str(form.get("workbook_path", "")))
    quarter_label = str(form.get("quarter_label", "")).strip()
    as_of_date = str(form.get("as_of_date", "")).strip()
    sheet_keys = [k for k in str(form.get("sheet_keys", "")).split(",") if k in _SHEET_KEYS]

    def _int(value, default=-1):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    mapping_kwargs: dict = {}
    for key in sheet_keys:
        fields = _SHEET_FIELD_LISTS[key]
        header_row = _int(form.get(f"header_row__{key}"), default=1)
        columns = {f: _int(form.get(f"col__{key}__{i}")) for i, f in enumerate(fields)}
        if key == "deal":
            mapping_kwargs["deal_columns"] = columns
            mapping_kwargs["deal_header_row"] = header_row
        else:
            mapping_kwargs["investor_columns"] = columns
            mapping_kwargs["investor_header_row"] = header_row

    return await _generate_and_respond(
        request, db, dest=dest, quarter_label=quarter_label,
        as_of_date=as_of_date, **mapping_kwargs,
    )


# ---------------------------------------------------------------------------
# Run detail / publish
# ---------------------------------------------------------------------------

@router.get("/run/{quarter_id}", response_class=HTMLResponse)
async def run_detail(
    request: Request,
    quarter_id: str,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
    published: int = 0,
) -> Response:
    quarter = (
        await db.execute(select(Quarter).where(Quarter.id == quarter_id))
    ).scalar_one_or_none()
    if not quarter:
        raise HTTPException(status_code=404, detail="Quarter not found.")

    rows = (
        await db.execute(
            select(Statement, Investor)
            .join(Investor, Statement.investor_id == Investor.id)
            .where(Statement.quarter_id == quarter_id)
            .order_by(Investor.name)
        )
    ).all()
    statements = [
        {"id": s.id, "name": inv.name, "email": inv.email} for s, inv in rows
    ]

    return templates.TemplateResponse(
        request,
        "operator/run_detail.html",
        {
            "failed": False,
            "quarter": quarter,
            "statements": statements,
            "statement_count": len(statements),
            "syndicate_available": bool(quarter.syndicate_pdf_path),
            "just_published": bool(published),
            "current_quarter": quarter.label,
        },
    )


@router.post("/publish")
async def dashboard_publish(
    request: Request,
    quarter_id: str = Form(...),
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await perform_publish(db, quarter_id)
    return RedirectResponse(url=f"/dashboard/run/{quarter_id}?published=1", status_code=303)


# ---------------------------------------------------------------------------
# PDF previews (operator may preview any statement — not investor-scoped)
# ---------------------------------------------------------------------------

@router.get("/preview/syndicate/{quarter_id}")
async def preview_syndicate(
    quarter_id: str,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    quarter = (
        await db.execute(select(Quarter).where(Quarter.id == quarter_id))
    ).scalar_one_or_none()
    if not quarter or not quarter.syndicate_pdf_path:
        raise HTTPException(status_code=404, detail="No syndicate report for this quarter.")
    return FileResponse(
        quarter.syndicate_pdf_path,
        media_type="application/pdf",
        content_disposition_type="inline",
    )


@router.get("/preview/statement/{statement_id}")
async def preview_statement(
    statement_id: str,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    statement = (
        await db.execute(select(Statement).where(Statement.id == statement_id))
    ).scalar_one_or_none()
    if not statement:
        raise HTTPException(status_code=404, detail="Statement not found.")
    return FileResponse(
        statement.pdf_path,
        media_type="application/pdf",
        content_disposition_type="inline",
    )


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------

@router.get("/audit", response_class=HTMLResponse)
async def audit_log(
    request: Request,
    _session: dict = Depends(_require_operator_ui),
    db: AsyncSession = Depends(get_db),
) -> Response:
    logs = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200))
    ).scalars().all()
    return templates.TemplateResponse(
        request,
        "operator/audit.html",
        {"logs": logs, "current_quarter": await _latest_quarter_label(db)},
    )
