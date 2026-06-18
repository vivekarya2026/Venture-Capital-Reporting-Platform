"""
LLM provider layer for K Street reporting.

One universal system prompt drives five features (investor/syndicate narrative,
reconciliation explainer, portfolio Q&A, report builder). One LLMProvider
interface with adapters for Local LM Studio / OpenAI (shared transport),
Anthropic, and Google. Local by default, swappable in Settings, graceful when
no provider is reachable.
"""
from __future__ import annotations

from .base import LLMError, LLMProvider, LLMResult
from .factory import build_provider, get_provider, get_tavily_key

__all__ = ["LLMError", "LLMProvider", "LLMResult", "build_provider", "get_provider", "get_tavily_key"]
