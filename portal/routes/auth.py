"""
Auth routes: magic-link request and verification.

POST /auth/request-link  — investor submits email; response is identical
                           whether email is recognized or not (no enumeration)
GET  /auth/verify        — investor clicks link; sets session cookie
GET  /auth/logout        — clears session cookie
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import AuthError, generate_magic_link, verify_magic_link
from ..config import settings
from ..database import get_db
from ..email import send_magic_link
from ..models import Investor

router = APIRouter()
_signer = URLSafeTimedSerializer(settings.secret_key)

SESSION_COOKIE = "ksc_session"
SESSION_MAX_AGE = 60 * 60 * 8  # 8 hours


class MagicLinkRequest(BaseModel):
    email: EmailStr


@router.post("/request-link", status_code=200)
async def request_magic_link(
    body: MagicLinkRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Request a magic link. Always returns 200 to prevent email enumeration.
    Email delivery failures are logged but not surfaced to the caller.
    """
    url = await generate_magic_link(body.email, db)
    if url:
        try:
            investor_result = await db.execute(
                __import__("sqlalchemy", fromlist=["select"]).select(Investor)
                .where(Investor.email == body.email)
            )
            investor = investor_result.scalar_one_or_none()
            name = investor.name if investor else "Investor"
            await send_magic_link(body.email, url, name)
        except Exception:
            pass  # log in production; never expose delivery errors to caller
    return {"message": "If that email is on our investor list, a link is on its way."}


@router.get("/verify")
async def verify_link(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Verify magic-link token and set a signed session cookie."""
    try:
        investor = await verify_magic_link(token, db)
    except AuthError as exc:
        return HTMLResponse(
            content=_expired_link_html(str(exc)),
            status_code=401,
        )

    session_value = _signer.dumps({"investor_id": investor.id, "email": investor.email})
    response = RedirectResponse(url="/portal/statement", status_code=302)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_value,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,  # set True in production (HTTPS)
    )
    return response


@router.get("/logout")
async def logout() -> Response:
    response = RedirectResponse(url="/auth/login", status_code=302)
    response.delete_cookie(SESSION_COOKIE)
    return response


# ---------------------------------------------------------------------------
# Session helper (used by other routes)
# ---------------------------------------------------------------------------

def get_session(request: Request) -> dict | None:
    """Return the decoded session payload or None if missing/invalid/expired."""
    cookie = request.cookies.get(SESSION_COOKIE)
    if not cookie:
        return None
    try:
        return _signer.loads(cookie, max_age=SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None


# ---------------------------------------------------------------------------
# Minimal HTML for the expired-link state
# ---------------------------------------------------------------------------

def _expired_link_html(message: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Link Expired — K Street Capital</title>
  <link rel="stylesheet" href="/static/css/portal.css">
</head>
<body>
  <header class="brand-header"><span class="brand-name">K Street Capital</span></header>
  <main class="login-container">
    <h1>Link expired</h1>
    <p>{message}</p>
    <a class="btn-primary" href="/auth/login">Request a new link</a>
  </main>
</body>
</html>"""
