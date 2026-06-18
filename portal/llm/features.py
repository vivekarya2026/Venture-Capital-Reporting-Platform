"""
The five LLM features, each grounded in computed numbers only.

Every feature builds a structured payload from the calculator dataclasses (never
raw spreadsheet text), calls the provider with the one universal system prompt,
and falls back to a deterministic templated summary on any LLMError. The model's
output is prose (or, for report_builder, JSON) — no number it emits is ever
written back into a metric field; PDFs render numbers from the engine.
"""
from __future__ import annotations

from .base import LLMError, LLMProvider
from .fallback import FALLBACKS
from .openai_compatible import extract_json
from .prompts import (
    INVESTOR_EMAIL_DRAFT,
    INVESTOR_NARRATIVE,
    PORTFOLIO_QA,
    RECONCILIATION_EXPLAINER,
    REPORT_BUILDER,
    SYNDICATE_NARRATIVE,
    SYSTEM_PROMPT,
    WEB_RESEARCH,
)

# ---------------------------------------------------------------------------
# Web context (Tavily) — optional, pre-fetched in the route and injected here
# ---------------------------------------------------------------------------

def _sources(web_context: dict | None) -> list[dict]:
    """Ordered [{title, url}] for citation; [n] markers map to this order."""
    if not web_context:
        return []
    return [{"title": r.get("title"), "url": r.get("url")}
            for r in web_context.get("results", []) or []]


# ---------------------------------------------------------------------------
# Number formatting for payloads — rounded so the model restates clean figures
# ---------------------------------------------------------------------------

def _m(v) -> float | None:
    return round(float(v)) if isinstance(v, (int, float)) else None


def _r(v, places: int) -> float | None:
    return round(float(v), places) if isinstance(v, (int, float)) else None


# ---------------------------------------------------------------------------
# Payload builders
# ---------------------------------------------------------------------------

def investor_payload(inv, portfolio) -> dict:
    return {
        "task": INVESTOR_NARRATIVE,
        "investor": {
            "name": inv.investor_name,
            "paid_in": _m(inv.total_paid_in),
            "current_value": _m(inv.total_current_value),
            "distributions": _m(inv.total_distributions),
            "net_irr": _r(inv.portfolio_irr, 4),
            "net_moic": _r(inv.portfolio_moic, 2),
            "positions": [
                {"company": p.company, "industry": p.industry, "stage": p.stage,
                 "current_value": _m(p.current_value), "distributions": _m(p.distributions),
                 "net_moic": _r(p.moic, 2)}
                for p in inv.positions
            ],
            "largest_industry": inv.allocation_by_industry[0].label if inv.allocation_by_industry else None,
            "largest_industry_pct": _r(inv.allocation_by_industry[0].pct, 3) if inv.allocation_by_industry else None,
        },
        "portfolio_context": {
            "gross_irr": _r(portfolio.gross_irr, 4),
            "gross_moic": _r(portfolio.gross_moic, 2),
            "dpi": _r(portfolio.dpi, 2),
        },
    }


def syndicate_payload(portfolio, n_investors: int) -> dict:
    return {
        "task": SYNDICATE_NARRATIVE,
        "portfolio": {
            "total_invested": _m(portfolio.total_invested),
            "current_value": _m(portfolio.total_current_value),
            "distributions": _m(portfolio.total_distributions),
            "gross_irr": _r(portfolio.gross_irr, 4),
            "gross_moic": _r(portfolio.gross_moic, 2),
            "dpi": _r(portfolio.dpi, 2),
            "n_investors": n_investors,
            "n_companies": len(portfolio.deal_metrics),
            "by_industry": [{"label": s.label, "pct": _r(s.pct, 3)} for s in portfolio.allocation_by_industry],
            "by_stage": [{"label": s.label, "pct": _r(s.pct, 3)} for s in portfolio.allocation_by_stage],
            "exits": [d.company for d in portfolio.deal_metrics if "exit" in (d.status or "").lower()],
        },
    }


# ---------------------------------------------------------------------------
# Feature services
# ---------------------------------------------------------------------------

def _complete(provider: LLMProvider, payload: dict, *, max_tokens: int, temperature: float = 0.3) -> str:
    return provider.complete(
        system_prompt=SYSTEM_PROMPT, payload=payload, max_tokens=max_tokens, temperature=temperature
    ).text


def narrate_investor(provider: LLMProvider, inv, portfolio, *, web_context: dict | None = None) -> dict:
    payload = investor_payload(inv, portfolio)
    if web_context:
        payload["web_context"] = web_context
    sources = _sources(web_context)
    try:
        return {"narrative": _complete(provider, payload, max_tokens=400), "ai_skipped": False,
                "sources": sources, "web_used": bool(web_context)}
    except LLMError as exc:
        return {"narrative": FALLBACKS[INVESTOR_NARRATIVE](payload),
                "ai_skipped": True, "ai_skip_reason": exc.reason,
                "sources": sources, "web_used": bool(web_context)}


def investor_email_payload(inv, portfolio) -> dict:
    base = investor_payload(inv, portfolio)
    return {
        "task": INVESTOR_EMAIL_DRAFT,
        "investor": base["investor"],
        "portfolio_context": base["portfolio_context"],
    }


def draft_investor_email(provider: LLMProvider, inv, portfolio, *, web_context: dict | None = None) -> dict:
    """Draft a personalized investor email. Returns {subject, body, ai_skipped, ...}.

    The model is asked for `Subject: ...` on the first line, then a blank line, then
    the body — we split on the first blank line and degrade gracefully.
    """
    payload = investor_email_payload(inv, portfolio)
    if web_context:
        payload["web_context"] = web_context
    sources = _sources(web_context)
    try:
        text = _complete(provider, payload, max_tokens=320)
        subject, body = _split_email(text, inv.investor_name)
        if not body.strip():  # model returned nothing usable → deterministic draft
            fb = FALLBACKS[INVESTOR_EMAIL_DRAFT](payload)
            return {"subject": fb["subject"], "body": fb["body"], "ai_skipped": True,
                    "ai_skip_reason": "empty_response", "sources": sources, "web_used": bool(web_context)}
        return {"subject": subject, "body": body, "ai_skipped": False,
                "sources": sources, "web_used": bool(web_context)}
    except LLMError as exc:
        fb = FALLBACKS[INVESTOR_EMAIL_DRAFT](payload)
        return {"subject": fb["subject"], "body": fb["body"],
                "ai_skipped": True, "ai_skip_reason": exc.reason,
                "sources": sources, "web_used": bool(web_context)}


def _split_email(text: str, name: str) -> tuple[str, str]:
    raw = (text or "").strip()
    lines = raw.split("\n")
    if lines and lines[0].lower().startswith("subject:"):
        subject = lines[0].split(":", 1)[1].strip()
        body = "\n".join(lines[1:]).strip()
        return (subject or f"Your portfolio update — {name}", body or raw)
    return (f"Your portfolio update — {name}", raw)


def narrate_syndicate(provider: LLMProvider, portfolio, n_investors: int,
                      *, web_context: dict | None = None) -> dict:
    payload = syndicate_payload(portfolio, n_investors)
    if web_context:
        payload["web_context"] = web_context
    sources = _sources(web_context)
    try:
        return {"narrative": _complete(provider, payload, max_tokens=450), "ai_skipped": False,
                "sources": sources, "web_used": bool(web_context)}
    except LLMError as exc:
        return {"narrative": FALLBACKS[SYNDICATE_NARRATIVE](payload),
                "ai_skipped": True, "ai_skip_reason": exc.reason,
                "sources": sources, "web_used": bool(web_context)}


def explain_reconciliation(provider: LLMProvider, flag: dict) -> dict:
    payload = {"task": RECONCILIATION_EXPLAINER, "flag": flag}
    try:
        return {"explanation": _complete(provider, payload, max_tokens=300), "ai_skipped": False}
    except LLMError as exc:
        return {"explanation": FALLBACKS[RECONCILIATION_EXPLAINER](payload),
                "ai_skipped": True, "ai_skip_reason": exc.reason}


def answer_question(provider: LLMProvider, question: str, figures: dict,
                    *, web_context: dict | None = None) -> dict:
    payload = {"task": PORTFOLIO_QA, "question": question, "figures": figures}
    if web_context:
        payload["web_context"] = web_context
    sources = _sources(web_context)
    max_tokens = 500 if web_context else 350  # leave room for citations
    try:
        return {"answer": _complete(provider, payload, max_tokens=max_tokens, temperature=0.1),
                "grounded": True, "ai_skipped": False,
                "sources": sources, "web_used": bool(web_context)}
    except LLMError as exc:
        return {"answer": FALLBACKS[PORTFOLIO_QA](payload), "grounded": False,
                "ai_skipped": True, "ai_skip_reason": exc.reason,
                "sources": sources, "web_used": bool(web_context)}


def research(provider: LLMProvider, question: str, web_context: dict | None) -> dict:
    """Web-grounded research: synthesize a cited answer from Tavily results only.

    Honors the "answer is grounded in cited sources" contract — with no web
    context (no key / no results) it returns a deterministic note rather than
    letting the model answer from unsourced prior knowledge.
    """
    payload = {"task": WEB_RESEARCH, "question": question,
               "web_context": web_context or {"answer": None, "results": []}}
    sources = _sources(web_context)
    if not web_context or not web_context.get("results"):
        return {"answer": FALLBACKS[WEB_RESEARCH](payload), "sources": sources,
                "web_used": bool(web_context), "ai_skipped": False}
    try:
        return {"answer": _complete(provider, payload, max_tokens=600),
                "sources": sources, "web_used": True, "ai_skipped": False}
    except LLMError as exc:
        return {"answer": FALLBACKS[WEB_RESEARCH](payload), "sources": sources,
                "web_used": True, "ai_skipped": True, "ai_skip_reason": exc.reason}


def build_report_filters(provider: LLMProvider, request: str, available_filters: dict) -> dict:
    payload = {
        "task": REPORT_BUILDER,
        "request": request,
        "available_filters": available_filters,
        "schema": {"filters": "object of field->list of allowed values",
                   "clarifying_question": "string or null if unambiguous"},
    }
    try:
        text = provider.complete(system_prompt=SYSTEM_PROMPT, payload=payload,
                                 max_tokens=300, temperature=0.0).text
        data = extract_json(text)
        return {
            "filters": data.get("filters", {}),
            "clarifying_question": data.get("clarifying_question"),
            "ai_skipped": False,
        }
    except LLMError as exc:
        fb = FALLBACKS[REPORT_BUILDER](payload)
        return {"filters": fb["filters"], "clarifying_question": fb["clarifying_question"],
                "note": fb["note"], "ai_skipped": True, "ai_skip_reason": exc.reason}
