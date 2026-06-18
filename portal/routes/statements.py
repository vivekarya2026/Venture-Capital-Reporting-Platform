"""
Investor portal routes: statement view and PDF download.

All routes require a valid session cookie (set by /auth/verify).
Per-investor isolation is enforced by querying with investor_id from
the session — never from a URL parameter.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Investor, Quarter, Statement
from .auth import get_session

router = APIRouter()


def _require_session(request: Request) -> dict:
    session = get_session(request)
    if not session:
        raise HTTPException(status_code=302, headers={"Location": "/auth/login"})
    return session


@router.get("/statement", response_class=HTMLResponse)
async def view_statement(
    request: Request,
    session: dict = Depends(_require_session),
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    """Show the investor's most recent published statement."""
    investor_id = session["investor_id"]

    investor_result = await db.execute(select(Investor).where(Investor.id == investor_id))
    investor = investor_result.scalar_one_or_none()
    if not investor:
        raise HTTPException(status_code=403)

    # Latest published quarter
    quarter_result = await db.execute(
        select(Quarter)
        .where(Quarter.is_published == True)
        .order_by(Quarter.published_at.desc())
        .limit(1)
    )
    quarter = quarter_result.scalar_one_or_none()
    if not quarter:
        return HTMLResponse(content=_no_statements_html(investor.name), status_code=200)

    # Statement scoped to THIS investor only
    stmt_result = await db.execute(
        select(Statement)
        .where(Statement.investor_id == investor_id, Statement.quarter_id == quarter.id)
    )
    statement = stmt_result.scalar_one_or_none()
    if not statement:
        return HTMLResponse(content=_no_statements_html(investor.name), status_code=200)

    return HTMLResponse(content=_statement_html(investor, quarter, statement))


@router.get("/statement/download")
async def download_statement(
    request: Request,
    session: dict = Depends(_require_session),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Stream the investor's PDF. Enforced by investor_id from session — not URL."""
    investor_id = session["investor_id"]

    quarter_result = await db.execute(
        select(Quarter)
        .where(Quarter.is_published == True)
        .order_by(Quarter.published_at.desc())
        .limit(1)
    )
    quarter = quarter_result.scalar_one_or_none()
    if not quarter:
        raise HTTPException(status_code=404, detail="No published statements found.")

    stmt_result = await db.execute(
        select(Statement)
        .where(Statement.investor_id == investor_id, Statement.quarter_id == quarter.id)
    )
    statement = stmt_result.scalar_one_or_none()
    if not statement:
        raise HTTPException(status_code=403)

    return FileResponse(
        path=statement.pdf_path,
        media_type="application/pdf",
        filename=f"KStreet_{quarter.label.replace(' ', '_')}_Statement.pdf",
    )


# ---------------------------------------------------------------------------
# Minimal Jinja-free HTML responses (no SPA dependency)
# ---------------------------------------------------------------------------

def _statement_html(investor: Investor, quarter: Quarter, statement: Statement) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Your Statement — K Street Capital</title>
  <link rel="stylesheet" href="/static/css/portal.css">
</head>
<body>
  <header class="brand-header">
    <span class="brand-name">K Street Capital</span>
    <a href="/auth/logout" class="logout-link">Sign out</a>
  </header>
  <main class="statement-container">
    <p class="statement-quarter">{quarter.label} &middot; as of {quarter.as_of_date}</p>
    <h1>Your Statement</h1>
    <p class="investor-name">{investor.name}</p>
    <div class="download-section">
      <a class="btn-primary" href="/portal/statement/download">
        Download PDF
      </a>
    </div>
    <p class="disclaimer">
      This statement is confidential and intended solely for the named investor.
    </p>
  </main>
</body>
</html>"""


def _no_statements_html(name: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>K Street Capital</title>
<link rel="stylesheet" href="/static/css/portal.css"></head>
<body>
  <header class="brand-header">
    <span class="brand-name">K Street Capital</span>
    <a href="/auth/logout" class="logout-link">Sign out</a>
  </header>
  <main class="statement-container">
    <h1>Hello, {name}</h1>
    <p>No statements have been published yet. You will receive an email when your statement is ready.</p>
  </main>
</body>
</html>"""
