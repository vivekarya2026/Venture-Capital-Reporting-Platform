"""Application settings loaded from environment variables."""
from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    secret_key: str = Field(..., description="Signing key for session cookies")
    database_url: str = Field("sqlite+aiosqlite:///./kstreet.db")
    portal_base_url: str = Field("http://localhost:8000")

    resend_api_key: str = Field(..., description="Resend API key for magic-link emails")
    email_from: str = Field("reporting@kstreetcapital.com")
    magic_link_ttl_seconds: int = Field(900)  # 15 minutes

    output_dir: str = Field("./output")
    encryption_key: str = Field(..., description="Fernet key for encrypting secrets at rest")

    operator_api_key: str = Field(..., description="Static bearer token for operator endpoints")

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
