"""
Anthropic adapter. Differences from the OpenAI shape encapsulated here: the
system prompt is a top-level `system=` parameter (not a message), and the reply
text is at resp.content[0].text.
"""
from __future__ import annotations

import time

from .base import LLMError, LLMResult, build_user_message


class AnthropicProvider:
    def __init__(self, *, base_url: str | None, api_key: str | None, model: str, provider: str = "anthropic"):
        self.base_url = base_url or None
        self.api_key = api_key
        self.model = model
        self.provider = provider

    def _client(self):
        try:
            import anthropic
        except ImportError as exc:
            raise LLMError("The anthropic package is not installed.", reason="no_provider") from exc
        kwargs = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return anthropic, anthropic.Anthropic(**kwargs)

    def _create(self, *, system, messages, max_tokens, temperature):
        anthropic, client = self._client()
        try:
            return client.messages.create(
                model=self.model, system=system or None, max_tokens=max_tokens,
                temperature=temperature, messages=messages,
            )
        except anthropic.AuthenticationError as exc:
            raise LLMError("The API key was not accepted.", reason="auth") from exc
        except anthropic.APITimeoutError as exc:
            raise LLMError("The model timed out.", reason="timeout") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Couldn't reach Anthropic — check the base URL/key.", reason="unreachable") from exc
        except anthropic.APIError as exc:
            raise LLMError(f"LLM service error: {exc}", reason="bad_response") from exc

    def complete(self, *, system_prompt, payload, max_tokens=700, temperature=0.3) -> LLMResult:
        t0 = time.perf_counter()
        resp = self._create(
            system=system_prompt,
            messages=[{"role": "user", "content": build_user_message(payload)}],
            max_tokens=max_tokens, temperature=temperature,
        )
        blocks = getattr(resp, "content", None) or []
        text = getattr(blocks[0], "text", "") if blocks else ""
        return LLMResult(
            text=(text or "").strip(),
            model=getattr(resp, "model", self.model) or self.model,
            provider=self.provider,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    def test_connection(self) -> str:
        resp = self._create(system=None, messages=[{"role": "user", "content": "ping"}],
                            max_tokens=1, temperature=0.0)
        return getattr(resp, "model", self.model) or self.model
