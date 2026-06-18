"""
App-level tests for the operator JSON API (FastAPI), focused on the new
syndicate download + research + Tavily-settings endpoints.

Uses an in-memory SQLite DB (StaticPool so the route's session and the test
share one DB) and httpx.ASGITransport — lifespan is not run, so the real
kstreet.db is never touched. The operator Bearer is the configured key.

Settings() has required fields; they come from the repo .env (the same way the
other tests import portal.* modules).
"""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from portal.config import settings
from portal.database import Base, get_db
from portal.main import app

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE = REPO_ROOT / "sample_workbook.xlsx"

# WeasyPrint needs system libs (pango); skip render tests if unavailable.
try:
    import weasyprint  # noqa: F401
    _WEASY = True
except Exception:
    _WEASY = False

AUTH = {"Authorization": f"Bearer {settings.operator_api_key}"}


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:", poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def _get_db():
        async with Session() as s:
            yield s

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
    await engine.dispose()


# ---------------------------------------------------------------------------
# Dashboard data contract — the SPA dashboard reuses /compute
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_compute_exposes_dashboard_contract(client):
    r = await client.post("/operator/compute", json={"workbook_path": str(SAMPLE)}, headers=AUTH)
    assert r.status_code == 200, r.text
    d = r.json()
    pkeys = {"gross_irr", "gross_moic", "dpi", "allocation_by_industry", "allocation_by_stage"}
    assert pkeys <= set(d["portfolio"])
    assert {"companies", "investors", "commitments"} <= set(d["counts"])
    assert {"all_clear", "n_flags"} <= set(d["reconciliation"])


# ---------------------------------------------------------------------------
# Syndicate download
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_operator_routes_need_no_auth(client):
    # Operator auth was removed: a request with NO Authorization header is processed
    # (here a bad workbook yields 422), never rejected with 401/403.
    r = await client.post(
        "/operator/render/syndicate",
        json={"workbook_path": "/no/such/file.xlsx", "scope": "no_narrative"},
    )
    assert r.status_code not in (401, 403)
    assert r.status_code == 422


@pytest.mark.skipif(not _WEASY, reason="WeasyPrint libs unavailable")
@pytest.mark.asyncio
async def test_render_syndicate_returns_pdf(client):
    r = await client.post(
        "/operator/render/syndicate",
        json={"workbook_path": str(SAMPLE), "scope": "no_narrative", "quarter_label": "Q2 2026"},
        headers=AUTH,
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"
    assert "syndicate_report_q2_2026.pdf" in r.headers.get("content-disposition", "")


@pytest.mark.asyncio
async def test_render_syndicate_bad_workbook_is_422(client):
    r = await client.post(
        "/operator/render/syndicate",
        json={"workbook_path": "/no/such/file.xlsx", "scope": "no_narrative"},
        headers=AUTH,
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Tavily settings — round-trip never leaks the key
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_settings_tavily_roundtrip_never_leaks(client):
    r = await client.get("/operator/settings/llm", headers=AUTH)
    assert r.status_code == 200
    assert "tavily_key_set" in r.json()

    r = await client.put("/operator/settings/llm", headers=AUTH, json={
        "provider": "local", "base_url": "http://x/v1", "model": "gemma",
        "tavily_api_key": "tvly-SECRET",
    })
    assert r.status_code == 200, r.text
    assert r.json()["tavily_key_set"] is True
    assert "tvly-SECRET" not in r.text  # ciphertext only, never the plaintext

    r = await client.get("/operator/settings/llm", headers=AUTH)
    assert r.json()["tavily_key_set"] is True
    assert "tvly-SECRET" not in r.text


# ---------------------------------------------------------------------------
# Research — degrades gracefully with no key (no 500)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_research_no_key_degrades(client, monkeypatch):
    async def _no_key(_db):
        return None
    monkeypatch.setattr("portal.routes.ai.get_tavily_key", _no_key)

    r = await client.post(
        "/operator/research", json={"question": "what is K Street?"}, headers=AUTH)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["web_used"] is False
    assert d["sources"] == []
    assert d["answer"]  # deterministic note
