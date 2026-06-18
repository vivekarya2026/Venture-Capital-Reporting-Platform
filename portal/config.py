"""Application settings loaded from environment variables."""
from __future__ import annotations

import secrets as _secrets

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Auto-generated if unset so a fresh deploy can't crash on a missing secret.
    # A blueprint/host that injects stable values (Render generateValue) or a
    # local .env still takes precedence; the factory is only a fallback.
    secret_key: str = Field(default_factory=lambda: _secrets.token_hex(32),
                            description="Signing key for session cookies")
    database_url: str = Field("sqlite+aiosqlite:///./kstreet.db")
    portal_base_url: str = Field("http://localhost:8000")

    resend_api_key: str | None = Field(None, description="Resend API key for magic-link emails (Scale feature; optional)")
    email_from: str = Field("reporting@kstreetcapital.com")
    magic_link_ttl_seconds: int = Field(900)  # 15 minutes

    # Public-deployment gate. When app_password is set, an HTTP Basic Auth
    # middleware protects every route (except /health) — the browser then
    # auto-resends the credentials to the same-origin SPA + operator API, so no
    # frontend change is needed. Unset (the local default) means no gate, so the
    # local single-operator UX is unchanged.
    app_username: str = Field("operator", description="Basic-auth username for a public deploy")
    app_password: str | None = Field(None, description="Basic-auth password; unset disables the gate (local default)")

    output_dir: str = Field("./output")
    # Optional: if unset, crypto.py generates an ephemeral Fernet key (secrets in
    # Settings won't survive a restart). Set a stable key for persistence.
    encryption_key: str | None = Field(None, description="Fernet key for encrypting secrets at rest")

    operator_api_key: str = Field(default_factory=lambda: _secrets.token_urlsafe(32),
                                  description="Static bearer token for operator endpoints")

    # LLM provider — local by default (LM Studio, OpenAI-compatible, no key, no
    # egress). Swappable to OpenAI / Anthropic / Google in Settings without code.
    # These are fallback defaults; a saved LLMConfig row overrides them.
    llm_provider: str = Field("local", description="local | openai | anthropic | google")
    llm_base_url: str = Field("http://localhost:1234/v1", description="OpenAI-compatible base URL")
    llm_api_key: str | None = Field(None, description="API key for the LLM endpoint (none for local)")
    llm_model: str = Field("gemma", description="Model name served by the provider")

    # Web search (Tavily) — optional. Enables web-grounded research, chat, and
    # narratives. OFF by default: with no key set there is no egress, preserving
    # the local-first default. A saved LLMConfig.tavily_encrypted_key overrides this.
    tavily_api_key: str | None = Field(None, description="Tavily web-search API key (none = no web access)")

    # SMTP for report delivery (separate from Resend magic-link email). Optional;
    # delivery is disabled until configured. The password is a secret.
    smtp_host: str | None = Field(None)
    smtp_port: int = Field(587)
    smtp_user: str | None = Field(None)
    smtp_password: str | None = Field(None)
    smtp_from: str | None = Field(None)
    smtp_use_tls: bool = Field(True)

    # Allowed origin for the React SPA during development (CORS).
    spa_dev_origin: str = Field("http://localhost:5173")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()  # type: ignore[call-arg]  # populated from .env at startup
