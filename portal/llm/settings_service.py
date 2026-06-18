"""
LLMConfig persistence + test-connection.

The API key is encrypted at rest (portal.crypto) and is never returned to the
client — only `key_set: bool`. Re-saving without re-typing the key keeps the
stored one. test_connection builds a provider from a CANDIDATE config (not yet
saved) so the operator can verify before committing.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..crypto import encrypt
from ..models import LLMConfig
from . import web_search
from .base import LLMError
from .factory import build_provider


async def get_active_config(db: AsyncSession) -> LLMConfig | None:
    res = await db.execute(
        select(LLMConfig).where(LLMConfig.is_active == True).order_by(LLMConfig.updated_at.desc())  # noqa: E712
    )
    return res.scalars().first()


def public_view(cfg: LLMConfig | None, defaults) -> dict:
    """Serializable settings for the SPA — never includes the key."""
    if cfg is None:
        return {
            "provider": defaults.llm_provider,
            "base_url": defaults.llm_base_url,
            "model": defaults.llm_model,
            "key_set": bool(defaults.llm_api_key),
            "tavily_key_set": bool(defaults.tavily_api_key),
            "source": "default",
        }
    return {
        "provider": cfg.provider,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "key_set": cfg.encrypted_key is not None,
        "tavily_key_set": cfg.tavily_encrypted_key is not None,
        "source": "saved",
    }


async def upsert_config(
    db: AsyncSession, *, provider: str, base_url: str, model: str,
    api_key: str | None, tavily_api_key: str | None = None,
) -> LLMConfig:
    cfg = await get_active_config(db)
    if cfg is None:
        cfg = LLMConfig(provider=provider, base_url=base_url, model=model, is_active=True)
        db.add(cfg)
    else:
        cfg.provider = provider
        cfg.base_url = base_url
        cfg.model = model
    # Only overwrite a key when a new one is actually supplied (blank = keep existing).
    if api_key:
        cfg.encrypted_key = encrypt(api_key)
    if tavily_api_key:
        cfg.tavily_encrypted_key = encrypt(tavily_api_key)
    await db.commit()
    await db.refresh(cfg)
    return cfg


def test_connection(*, provider: str, base_url: str, model: str, api_key: str | None) -> dict:
    """Blocking; call via run_in_threadpool. Returns {ok, model_name?, reason?}."""
    prov = build_provider(provider, base_url, model, api_key)
    try:
        name = prov.test_connection()
        return {"ok": True, "model_name": name}
    except LLMError as exc:
        return {"ok": False, "reason": exc.reason, "detail": str(exc)}
    except Exception as exc:  # never let a provider quirk 500 the endpoint
        return {"ok": False, "reason": "bad_response", "detail": str(exc)}


def test_tavily(*, api_key: str | None) -> dict:
    """Blocking; call via run_in_threadpool. Returns {ok, reason?, detail?}."""
    return web_search.test_key(api_key)
