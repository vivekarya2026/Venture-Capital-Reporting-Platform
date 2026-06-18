"""
LLMProvider interface and shared types.

One method matters: complete(system_prompt, payload) → text. Every adapter
serializes the structured payload into the user message (TASK label + JSON) so
the model narrates numbers it is given and never computes its own. LLMError
carries a machine-usable `reason` so callers (test-connection, graceful
degradation) branch on cause, not on string matching.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

# reason ∈ {"unreachable", "auth", "timeout", "bad_response", "no_provider"}
class LLMError(Exception):
    def __init__(self, message: str, *, reason: str = "bad_response"):
        super().__init__(message)
        self.reason = reason


@dataclass
class LLMResult:
    text: str
    model: str
    provider: str
    latency_ms: int


def build_user_message(payload: dict) -> str:
    """TASK label + pretty JSON — the model's whole input besides the system prompt."""
    task = payload.get("task", "")
    return f"TASK: {task}\n\nDATA (JSON):\n{json.dumps(payload, ensure_ascii=False, indent=2)}"


@runtime_checkable
class LLMProvider(Protocol):
    def complete(
        self, *, system_prompt: str, payload: dict, max_tokens: int = 700, temperature: float = 0.3
    ) -> LLMResult: ...

    def test_connection(self) -> str: ...
