"""
Google Gemini adapter. Gemini exposes an OpenAI-compatible endpoint, so this is
the shared OpenAI transport pointed at Gemini's base URL — a config preset, not
new transport code.
"""
from __future__ import annotations

from .openai_compatible import OpenAICompatibleProvider

GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai/"


class GoogleProvider(OpenAICompatibleProvider):
    def __init__(self, *, base_url: str | None, api_key: str | None, model: str):
        super().__init__(
            base_url=base_url or GEMINI_OPENAI_BASE,
            api_key=api_key,
            model=model,
            provider="google",
        )
