"""
Tests for the Tavily web-search client and the web-context feature wiring.

No network: httpx is monkeypatched. The invariants here are the safety ones —
the zero-egress gate (no key → no HTTP call), graceful degradation (any failure
→ None, callers behave as if web access were off), and that web context is
optional and never changes the no-context behavior.
"""
from __future__ import annotations

import httpx

from portal.llm import features, web_search
from portal.llm.base import LLMResult

# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------

class FakeResp:
    def __init__(self, status: int = 200, payload: dict | None = None):
        self.status_code = status
        self._payload = payload or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class FakeClient:
    def __init__(self, resp: FakeResp | None = None, exc: Exception | None = None):
        self._resp = resp
        self._exc = exc

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def post(self, *a, **k):
        if self._exc:
            raise self._exc
        return self._resp


def _patch_client(monkeypatch, *, resp=None, exc=None, counter=None):
    def factory(**_kw):
        if counter is not None:
            counter["n"] += 1
        return FakeClient(resp=resp, exc=exc)
    monkeypatch.setattr(web_search.httpx, "Client", factory)


class StubProvider:
    """Captures the payload it is asked to complete; returns fixed text."""
    def __init__(self, text: str = "ok"):
        self.text = text
        self.captured: dict | None = None

    def complete(self, *, system_prompt, payload, max_tokens=700, temperature=0.3):
        self.captured = payload
        return LLMResult(text=self.text, model="stub", provider="stub", latency_ms=1)

    def test_connection(self):
        return "stub"


# ---------------------------------------------------------------------------
# search() — normalization + graceful degradation
# ---------------------------------------------------------------------------

def test_search_normalizes_and_trims(monkeypatch):
    payload = {"answer": "A", "results": [
        {"title": "T", "url": "http://u", "content": "x" * 999},
        {"url": "http://v"},  # no title → falls back to url
    ]}
    _patch_client(monkeypatch, resp=FakeResp(200, payload))
    out = web_search.search("key", "q")
    assert out is not None
    assert out["answer"] == "A"
    assert out["results"][0]["title"] == "T"
    assert len(out["results"][0]["content"]) <= 500
    assert out["results"][1]["title"] == "http://v"  # url fallback


def test_search_no_key_makes_no_http_call(monkeypatch):
    counter = {"n": 0}
    _patch_client(monkeypatch, resp=FakeResp(200, {}), counter=counter)
    assert web_search.search(None, "q") is None
    assert web_search.search("", "q") is None
    assert web_search.search("key", "   ") is None  # blank query
    assert counter["n"] == 0  # the zero-egress gate fired before any HTTP


def test_search_timeout_returns_none(monkeypatch):
    _patch_client(monkeypatch, exc=httpx.TimeoutException("slow"))
    assert web_search.search("key", "q") is None


def test_search_http_error_returns_none(monkeypatch):
    _patch_client(monkeypatch, resp=FakeResp(500, {}))
    assert web_search.search("key", "q") is None


# ---------------------------------------------------------------------------
# test_key() — reason mapping
# ---------------------------------------------------------------------------

def test_test_key_no_key():
    assert web_search.test_key(None)["reason"] == "no_key"


def test_test_key_auth(monkeypatch):
    _patch_client(monkeypatch, resp=FakeResp(401))
    r = web_search.test_key("bad")
    assert r["ok"] is False and r["reason"] == "auth"


def test_test_key_ok(monkeypatch):
    _patch_client(monkeypatch, resp=FakeResp(200))
    assert web_search.test_key("good")["ok"] is True


def test_test_key_timeout(monkeypatch):
    _patch_client(monkeypatch, exc=httpx.TimeoutException("slow"))
    assert web_search.test_key("k")["reason"] == "timeout"


# ---------------------------------------------------------------------------
# Feature wiring — web context is optional and never changes no-context behavior
# ---------------------------------------------------------------------------

def test_answer_question_no_web_is_unchanged():
    sp = StubProvider("the answer")
    out = features.answer_question(sp, "how much?", {"total": 1})
    assert out["grounded"] is True
    assert out["web_used"] is False
    assert out["sources"] == []
    assert "web_context" not in sp.captured  # nothing injected


def test_web_context_flows_into_payload_and_sources():
    sp = StubProvider("Per the news [1].")
    web = {"answer": None, "results": [{"title": "T", "url": "http://u", "content": "c"}]}
    out = features.answer_question(sp, "q", {"total": 1}, web_context=web)
    assert sp.captured["web_context"] == web
    assert out["sources"] == [{"title": "T", "url": "http://u"}]
    assert out["web_used"] is True


def test_research_no_context_returns_honest_note():
    out = features.research(StubProvider(), "what is X?", None)
    assert out["web_used"] is False
    assert out["sources"] == []
    assert out["ai_skipped"] is False
    assert out["answer"]  # deterministic note, not a hallucinated answer


def test_research_with_context_synthesizes():
    sp = StubProvider("X is a company [1].")
    web = {"answer": "a", "results": [{"title": "T", "url": "http://u", "content": "c"}]}
    out = features.research(sp, "what is X?", web)
    assert out["web_used"] is True
    assert out["answer"] == "X is a company [1]."
    assert out["sources"] == [{"title": "T", "url": "http://u"}]
