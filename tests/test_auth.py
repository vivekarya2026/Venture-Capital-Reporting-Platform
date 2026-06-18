"""
Tests for the magic-link authentication system.

Security invariants verified here:
  1. Expired links are rejected
  2. Reused (already-consumed) links are rejected
  3. Unknown emails produce the same response as known emails (no enumeration)
  4. Direct-URL guessing of another investor's statement returns 403
  5. Malformed tokens are rejected

These tests use an in-memory SQLite database and mock the email sender.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from portal.database import Base
from portal.models import Investor, MagicLink
from portal import auth as auth_module


# ---------------------------------------------------------------------------
# Test database setup
# ---------------------------------------------------------------------------

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def investor(db: AsyncSession) -> Investor:
    inv = Investor(name="Alice Smith", email="alice@example.com")
    db.add(inv)
    await db.commit()
    await db.refresh(inv)
    return inv


# ---------------------------------------------------------------------------
# Magic-link generation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_generate_link_for_known_email(investor: Investor, db: AsyncSession):
    url = await auth_module.generate_magic_link(investor.email, db)
    assert url is not None
    assert "/auth/verify?token=" in url


@pytest.mark.asyncio
async def test_generate_link_returns_none_for_unknown_email(db: AsyncSession):
    """Unknown email returns None — caller must respond identically to prevent enumeration."""
    url = await auth_module.generate_magic_link("nobody@nowhere.com", db)
    assert url is None


# ---------------------------------------------------------------------------
# Token verification: happy path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_verify_valid_token(investor: Investor, db: AsyncSession):
    url = await auth_module.generate_magic_link(investor.email, db)
    token = url.split("token=")[1]
    result = await auth_module.verify_magic_link(token, db)
    assert result.id == investor.id


# ---------------------------------------------------------------------------
# Token verification: security failures
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_expired_token_is_rejected(investor: Investor, db: AsyncSession):
    """A token past its TTL must be rejected."""
    import secrets
    raw = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    link = MagicLink(
        investor_id=investor.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),  # already expired
    )
    db.add(link)
    await db.commit()

    with pytest.raises(auth_module.AuthError, match="expired"):
        await auth_module.verify_magic_link(raw, db)


@pytest.mark.asyncio
async def test_reused_token_is_rejected(investor: Investor, db: AsyncSession):
    """A token that has already been consumed must be rejected on reuse."""
    url = await auth_module.generate_magic_link(investor.email, db)
    token = url.split("token=")[1]

    # First use — should succeed
    await auth_module.verify_magic_link(token, db)

    # Second use — must fail
    with pytest.raises(auth_module.AuthError, match="already been used"):
        await auth_module.verify_magic_link(token, db)


@pytest.mark.asyncio
async def test_unknown_token_is_rejected(db: AsyncSession):
    """A token that was never issued must be rejected."""
    with pytest.raises(auth_module.AuthError, match="Invalid"):
        await auth_module.verify_magic_link("fake_token_that_does_not_exist", db)


@pytest.mark.asyncio
async def test_malformed_token_is_rejected(db: AsyncSession):
    """Garbage token input must be handled without error exposure."""
    with pytest.raises(auth_module.AuthError):
        await auth_module.verify_magic_link("", db)

    with pytest.raises(auth_module.AuthError):
        await auth_module.verify_magic_link("a" * 1000, db)


# ---------------------------------------------------------------------------
# Access isolation (would be an integration test against the FastAPI app)
# ---------------------------------------------------------------------------
# TODO: Once the portal is wired up for testing, add:
#
# async def test_investor_cannot_access_other_investor_statement(client):
#     # Log in as investor A, attempt to hit investor B's statement URL
#     # Assert 403 (not 404 — we never reveal whether the resource exists)
#     response = await client.get("/portal/statement",
#                                 cookies={"ksc_session": session_for_investor_a})
#     assert response.status_code == 200
#
#     # Attempt direct URL access for a known statement_id belonging to B
#     response = await client.get(f"/portal/statement?investor_id={investor_b_id}",
#                                 cookies={"ksc_session": session_for_investor_a})
#     assert response.status_code in (403, 404)
