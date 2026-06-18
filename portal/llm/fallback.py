"""
Deterministic templated summaries used when no LLM is reachable.

These read ONLY numbers already in the payload (never compute) and produce clean
prose so every report still generates with the model down. The UI is told the AI
section was skipped; the figures are identical either way.
"""
from __future__ import annotations


def _money(v) -> str:
    return f"${v:,.0f}" if isinstance(v, (int, float)) else "n/a"


def _moic(v) -> str:
    return f"{v:.2f}x" if isinstance(v, (int, float)) else "n/a"


def investor_narrative(payload: dict) -> str:
    inv = payload.get("investor", {})
    name = inv.get("name", "This investor")
    paid = inv.get("paid_in")
    value = inv.get("current_value")
    moic = inv.get("net_moic")
    dist = inv.get("distributions")
    n = len(inv.get("positions", []) or [])
    parts = [
        f"{name} committed {_money(paid)} across {n} holding(s), now valued at {_money(value)} "
        f"for a MOIC of {_moic(moic)}."
    ]
    if isinstance(dist, (int, float)) and dist:
        parts.append(f"Distributions to date total {_money(dist)}.")
    parts.append("Active holdings will update as valuations change.")
    return " ".join(parts)


def syndicate_narrative(payload: dict) -> str:
    p = payload.get("portfolio", {})
    parts = [
        f"The 2022 vintage has invested {_money(p.get('total_invested'))}, now valued at "
        f"{_money(p.get('current_value'))} for a MOIC of {_moic(p.get('gross_moic'))}."
    ]
    if isinstance(p.get("distributions"), (int, float)) and p.get("distributions"):
        parts.append(f"Distributions to date total {_money(p.get('distributions'))}.")
    parts.append("Active holdings will update as valuations change.")
    return " ".join(parts)


def reconciliation_explainer(payload: dict) -> str:
    f = payload.get("flag", {})
    return (
        f"For {f.get('deal', 'this deal')}, our {f.get('check', 'figure')} is "
        f"{f.get('our_value')} versus the sheet's {f.get('provided_value')}. "
        "Automated explanation is unavailable; review the cash-flow dating and the "
        "residual-value convention to resolve the gap."
    )


def portfolio_qa(payload: dict) -> str:
    return "The AI assistant is unavailable right now, so this question can't be answered automatically. The report's figures remain accurate."


def report_builder(payload: dict) -> dict:
    # No interpretation possible without the model; return empty filters.
    return {"filters": {}, "clarifying_question": None,
            "note": "AI unavailable — set filters manually."}


def web_research(payload: dict) -> str:
    """Deterministic summary when the model is down but a web search ran.

    Lists the source titles/URLs without fabricating prose. If no sources were
    found either, says so plainly.
    """
    web = payload.get("web_context") or {}
    results = web.get("results") or []
    if not results:
        return ("Web research is unavailable right now, and no sources were retrieved. "
                "Set a Tavily API key in Settings to enable web-grounded research.")
    lines = [f"AI synthesis is unavailable, but the web search returned {len(results)} source(s):"]
    for i, r in enumerate(results, start=1):
        lines.append(f"[{i}] {r.get('title', 'Untitled')} — {r.get('url', '')}")
    return "\n".join(lines)


def investor_email_draft(payload: dict) -> dict:
    """Deterministic email when the model is down — restates payload numbers only."""
    inv = payload.get("investor", {})
    name = inv.get("name", "there")
    value = inv.get("current_value")
    moic = inv.get("net_moic")
    dist = inv.get("distributions")
    parts = [
        f"Dear {name},",
        "",
        f"Here is a short update on your K Street Capital position. Your holdings are currently "
        f"valued at {_money(value)} for a MOIC of {_moic(moic)}.",
    ]
    if isinstance(dist, (int, float)) and dist:
        parts.append(f"Distributions to date total {_money(dist)}.")
    parts.append("Your full statement is attached.")
    parts.append("")
    parts.append("K Street Capital")
    return {"subject": f"Your portfolio update — {name}", "body": "\n".join(parts)}


FALLBACKS = {
    "investor_narrative": investor_narrative,
    "syndicate_narrative": syndicate_narrative,
    "reconciliation_explainer": reconciliation_explainer,
    "portfolio_qa": portfolio_qa,
    "report_builder": report_builder,
    "web_research": web_research,
    "investor_email_draft": investor_email_draft,
}
