"""
OpenAI-compatible provider — the shared transport.

Serves both Local LM Studio and OpenAI (same code, different base URL + key) and
backs the Google adapter (Gemini's OpenAI-compatible endpoint). Holds the
JSON-mode retry and JSON extraction the column mapper and report builder reuse.
"""
from __future__ import annotations

import json
import re
import time

from .base import LLMError, LLMResult, build_user_message


class OpenAICompatibleProvider:
    def __init__(self, *, base_url: str, api_key: str | None, model: str, provider: str = "local"):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.provider = provider

    def _client(self):
        try:
            import openai
        except ImportError as exc:
            raise LLMError("The openai package is not installed.", reason="no_provider") from exc
        return openai, openai.OpenAI(base_url=self.base_url, api_key=self.api_key or "no-key")

    def _create(self, messages, *, max_tokens, temperature, json_mode=False):
        openai, client = self._client()
        kwargs = {"model": self.model, "messages": messages,
                  "max_tokens": max_tokens, "temperature": temperature}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            try:
                return client.chat.completions.create(**kwargs)
            except openai.BadRequestError:
                kwargs.pop("response_format", None)  # provider/model lacks JSON mode
                return client.chat.completions.create(**kwargs)
        except openai.AuthenticationError as exc:
            raise LLMError("The API key was not accepted.", reason="auth") from exc
        except openai.APITimeoutError as exc:
            raise LLMError("The model timed out.", reason="timeout") from exc
        except openai.APIConnectionError as exc:
            raise LLMError("Couldn't reach the LLM endpoint — check the base URL.", reason="unreachable") from exc
        except openai.APIError as exc:
            raise LLMError(f"LLM service error: {exc}", reason="bad_response") from exc

    def complete(self, *, system_prompt, payload, max_tokens=700, temperature=0.3) -> LLMResult:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": build_user_message(payload)},
        ]
        t0 = time.perf_counter()
        resp = self._create(messages, max_tokens=max_tokens, temperature=temperature)
        text = resp.choices[0].message.content if resp.choices else ""
        return LLMResult(
            text=(text or "").strip(),
            model=getattr(resp, "model", self.model) or self.model,
            provider=self.provider,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    def complete_messages_json(self, messages, *, max_tokens=2048, temperature=0.0) -> str:
        """Raw JSON-mode completion (for the column mapper / report builder)."""
        resp = self._create(messages, max_tokens=max_tokens, temperature=temperature, json_mode=True)
        return (resp.choices[0].message.content if resp.choices else "") or ""

    def test_connection(self) -> str:
        openai, client = self._client()
        try:
            data = getattr(client.models.list(), "data", None) or []
            if data:
                return getattr(data[0], "id", None) or self.model
        except Exception:
            pass  # some servers omit /models; fall back to a 1-token completion
        resp = self._create([{"role": "user", "content": "ping"}], max_tokens=1, temperature=0.0)
        return getattr(resp, "model", self.model) or self.model


def extract_json(text: str) -> dict:
    """Pull a JSON object out of a response that may include prose or code fences."""
    if not text:
        raise LLMError("The model returned an empty response.", reason="bad_response")
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start, end = candidate.find("{"), candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise LLMError("The model did not return a JSON object.", reason="bad_response")
    try:
        return json.loads(candidate[start:end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError("The model's response was not valid JSON.", reason="bad_response") from exc
