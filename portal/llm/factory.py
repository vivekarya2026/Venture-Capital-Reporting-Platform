"""
Provider registry + construction.

build_provider() maps a provider name to a concrete adapter. get_provider()
resolves the active LLMConfig row (decrypting its key) or falls back to the
settings defaults — so a fresh install talks to local LM Studio with no setup.
"""
from __future__ import annotations

from ..config import settings
from .anthropic_provider import AnthropicProvider
from .base import LLMProvider
from .google_provider import GoogleProvider
from .openai_compatible import OpenAICompatibleProvider


def build_provider(provider: str, base_url: str, model: str, api_key: str | None) -> LLMProvider:
    p = (provider or "local").lower()
    if p == "anthropic":
        return AnthropicProvider(base_url=base_url, api_key=api_key, model=model)
    if p == "google":
        return GoogleProvider(base_url=base_url, api_key=api_key, model=model)
    # local + openai share the OpenAI-compatible transport.
    return OpenAICompatibleProvider(base_url=base_url, api_key=api_key, model=model, provider=p)


async def get_provider(db) -> LLMProvider:
    """Build the active provider from the saved LLMConfig, else settings defaults."""
    from .settings_service import get_active_config  # lazy: avoids an import cycle

    cfg = await get_active_config(db)
    if cfg is not None:
        from ..crypto import decrypt
        key = decrypt(cfg.encrypted_key) if cfg.encrypted_key else None
        return build_provider(cfg.provider, cfg.base_url, cfg.model, key)
    return build_provider(settings.llm_provider, settings.llm_base_url,
                          settings.llm_model, settings.llm_api_key)


async def get_tavily_key(db) -> str | None:
    """Resolve the Tavily key from the saved LLMConfig (decrypted), else settings.

    Returns None when no key is set anywhere — callers then skip web access, so the
    local-first "zero egress" default holds with no configuration.
    """
    from .settings_service import get_active_config  # lazy: avoids an import cycle

    cfg = await get_active_config(db)
    if cfg is not None and cfg.tavily_encrypted_key:
        from ..crypto import decrypt
        return decrypt(cfg.tavily_encrypted_key)
    return settings.tavily_api_key
