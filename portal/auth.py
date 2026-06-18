"""
Magic-link authentication.

Flow:
  1. Investor submits email → generate_magic_link() → email sent
  2. Investor clicks link → verify_magic_link() → session cookie set

Security invariants:
  - Token is 32 random bytes, stored only as SHA-256 hash in the DB
  - TTL is configurable (default 15 minutes)
  - Token is marked used on first redemption; reuse is rejected
  - POST /auth/request-link returns 200 regardless of whether the email
    is on the investor list (no account enumeration)
  - Expired or invalid tokens return 401, never a redirect to another investor
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import Investor, MagicLink


class AuthError(Exception):
    """Raised when token verification fails."""


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def generate_magic_link(email: str, db: AsyncSession) -> str | None:
    """
    Generate a magic-link URL for the given email.
    Returns the URL if the investor exists, or None if not (caller should
    respond identically in both cases to avoid enumeration).
    """
    result = await db.execute(select(Investor).where(Investor.email == email))
    investor = result.scalar_one_or_none()
    if investor is None:
        return None

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = _now_utc() + timedelta(seconds=settings.magic_link_ttl_seconds)

    link = MagicLink(
        investor_id=investor.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(link)
    await db.commit()

    return f"{settings.portal_base_url}/auth/verify?token={raw_token}"


async def verify_magic_link(raw_token: str, db: AsyncSession) -> Investor:
    """
    Verify a magic-link token. Returns the Investor on success.
    Raises AuthError on: token not found, expired, or already used.
    Uses a SELECT FOR UPDATE to prevent concurrent redemption race.
    """
    token_hash = _hash_token(raw_token)
    result = await db.execute(
        select(MagicLink)
        .where(MagicLink.token_hash == token_hash)
        .with_for_update()
    )
    link = result.scalar_one_or_none()

    if link is None:
        raise AuthError("Invalid or unknown link.")
    if link.is_used:
        raise AuthError("This link has already been used. Please request a new one.")

    # Ensure expires_at is timezone-aware for comparison
    expires_at = link.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if _now_utc() > expires_at:
        raise AuthError("This link has expired. Please request a new one.")

    link.is_used = True
    await db.commit()

    investor_result = await db.execute(select(Investor).where(Investor.id == link.investor_id))
    return investor_result.scalar_one()
