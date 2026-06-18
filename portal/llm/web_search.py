"""
Tavily web-search client — the ONLY outbound web access in the platform.

Thin, dependency-light wrapper over the Tavily Search REST API (one POST), in the
same "thin adapter" style as the LLM providers. It is gated and graceful by
design, preserving the local-first ethos:

- It never fires without an api_key (the caller passes the operator's key, or None).
- search() NEVER raises into feature code: on a falsy key, timeout, connection
  error, non-2xx, or unparseable body it returns None, which every caller treats
  as "no web context" — behaving exactly as if web access were off.

Blocking (sync httpx.Client); call sites use fastapi.run_in_threadpool, matching
how provider.complete() and settings_service.test_connection() are invoked.
"""
from __future__ import annotations

import httpx

TAVILY_URL = "https://api.tavily.com/search"
_CONTENT_CAP = 500  # trim each result snippet to bound prompt size


def search(
    api_key: str | None,
    query: str,
    *,
    max_results: int = 5,
    include_answer: bool = True,
    timeout: float = 8.0,
) -> dict | None:
    """Run one Tavily search. Returns a normalized dict or None.

    Normalized shape: {"answer": str | None, "results": [{title, url, content}]}.
    None means "no web context available" (no key / network / timeout / bad
    response) — callers proceed as if web access were off.
    """
    if not api_key or not (query and query.strip()):
        return None
    body = {
        # api_key in the body (legacy) AND Bearer header (current) for compatibility.
        "api_key": api_key,
        "query": query,
        "max_results": max_results,
        "include_answer": include_answer,
        "search_depth": "basic",
    }
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(TAVILY_URL, json=body, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        # Any failure (timeout, connect, HTTP error, JSON parse) → graceful None.
        return None
    return _normalize(data)


def _normalize(data: dict) -> dict:
    results = []
    for r in data.get("results", []) or []:
        if not isinstance(r, dict):
            continue
        content = (r.get("content") or "")[:_CONTENT_CAP]
        results.append({
            "title": r.get("title") or r.get("url") or "Untitled",
            "url": r.get("url") or "",
            "content": content,
        })
    answer = data.get("answer")
    return {"answer": answer if isinstance(answer, str) else None, "results": results}


def test_key(api_key: str | None, *, timeout: float = 8.0) -> dict:
    """Validate a Tavily key with a trivial 1-result search.

    Returns {ok, reason?, detail?} mirroring settings_service.test_connection.
    reason ∈ {"no_key", "auth", "timeout", "unreachable", "bad_response"}.
    """
    if not api_key:
        return {"ok": False, "reason": "no_key", "detail": "No Tavily API key set."}
    body = {"api_key": api_key, "query": "ping", "max_results": 1, "search_depth": "basic"}
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(TAVILY_URL, json=body, headers=headers)
    except httpx.TimeoutException as exc:
        return {"ok": False, "reason": "timeout", "detail": str(exc)}
    except httpx.ConnectError as exc:
        return {"ok": False, "reason": "unreachable", "detail": str(exc)}
    except Exception as exc:  # never 500 the settings endpoint
        return {"ok": False, "reason": "bad_response", "detail": str(exc)}
    if resp.status_code in (401, 403):
        return {"ok": False, "reason": "auth", "detail": "Tavily rejected the API key."}
    if resp.status_code >= 400:
        return {"ok": False, "reason": "bad_response", "detail": f"HTTP {resp.status_code}"}
    return {"ok": True}
