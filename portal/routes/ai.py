"""
JSON API consumed by the React operator SPA. All routes require the operator
Bearer key. Compute/reconcile/narrate/chat reload + recompute the workbook per
call (cheap at this scale); the client holds the workbook path + confirmed
mapping and passes them back each time.
"""
from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..llm import features, get_provider, get_tavily_key, web_search
from ..llm.settings_service import (
    get_active_config,
    public_view,
    test_connection,
    test_tavily,
    upsert_config,
)
from ..models import BatchJob
from ..services import analyze_workbook
from ._deps import require_operator

router = APIRouter(dependencies=[Depends(require_operator)])


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class WorkbookRef(BaseModel):
    workbook_path: str
    deal_columns: dict[str, int] | None = None
    investor_columns: dict[str, int] | None = None
    deal_header_row: int | None = None
    investor_header_row: int | None = None
    residual_convention: str = "year_end"


class InvestorRef(WorkbookRef):
    investor_name: str


class NarrateBody(WorkbookRef):
    scope: str = "investor"          # "investor" | "syndicate"
    investor_name: str | None = None
    use_web: bool = False            # opt-in web grounding (off = zero egress)
    web_query: str | None = None     # what to search; defaults to a derived query
    narrative_override: str | None = None  # operator-authored narrative for the PDF (skips the LLM)


class ChatBody(WorkbookRef):
    question: str
    scope: str = "portfolio"         # "portfolio" | "investor"
    investor_name: str | None = None
    use_web: bool = False            # opt-in web grounding (off = zero egress)


class ReportBuilderBody(WorkbookRef):
    request: str


class ExplainBody(BaseModel):
    flag: dict


class BatchBody(WorkbookRef):
    quarter_label: str
    as_of_date: str | None = None
    include_narratives: bool = True


class SyndicateRenderBody(WorkbookRef):
    quarter_label: str = "Preview"   # WorkbookRef carries no label; default is safe
    scope: str = "syndicate"         # "no_narrative" suppresses the LLM narrative


class ResearchBody(BaseModel):
    question: str
    max_results: int = 5


class LLMSettingsBody(BaseModel):
    provider: str
    base_url: str
    model: str
    api_key: str | None = None
    tavily_api_key: str | None = None


class TavilyTestBody(BaseModel):
    api_key: str | None = None


# ---------------------------------------------------------------------------
# Compute helpers
# ---------------------------------------------------------------------------

def _load_kwargs(ref: WorkbookRef) -> dict:
    kw: dict = {}
    if ref.deal_columns:
        kw["deal_columns"] = ref.deal_columns
    if ref.investor_columns:
        kw["investor_columns"] = ref.investor_columns
    if ref.deal_header_row is not None:
        kw["deal_header_row"] = ref.deal_header_row
    if ref.investor_header_row is not None:
        kw["investor_header_row"] = ref.investor_header_row
    return kw


def _compute(ref: WorkbookRef):
    from engine import calculator, workbook
    data = workbook.load(ref.workbook_path, **_load_kwargs(ref))
    calc = calculator.compute(data, residual_convention=ref.residual_convention)
    return data, calc


def _slices(slices) -> list[dict]:
    return [{"label": s.label, "amount": s.amount, "pct": s.pct, "count": s.count} for s in slices]


def _timeline(tl) -> list[dict]:
    return [{"year": t.year, "net": t.net, "cumulative": t.cumulative} for t in tl]


def _portfolio_dict(p) -> dict:
    return {
        "total_invested": p.total_invested,
        "total_current_value": p.total_current_value,
        "total_distributions": p.total_distributions,
        "gross_irr": p.gross_irr,
        "gross_moic": p.gross_moic,
        "dpi": p.dpi,
        "allocation_by_industry": _slices(p.allocation_by_industry),
        "allocation_by_stage": _slices(p.allocation_by_stage),
        "cashflow_timeline": _timeline(p.cashflow_timeline),
        "deals": [
            {"company": d.company, "spv_code": d.spv_code, "stage": d.stage,
             "industry": d.industry, "status": d.status, "total_invested": d.total_invested,
             "residual_value": d.residual_value, "distributions": d.distributions,
             "irr_computed": d.irr_computed, "moic_computed": d.moic_computed,
             "irr_provided": d.irr_provided, "moic_provided": d.moic_provided}
            for d in p.deal_metrics
        ],
    }


def _investor_summary(inv) -> dict:
    return {
        "name": inv.investor_name, "email": inv.email, "is_active": inv.is_active,
        "entity_type": inv.entity_type,
        "paid_in": inv.total_paid_in, "current_value": inv.total_current_value,
        "distributions": inv.total_distributions,
        "irr": inv.portfolio_irr, "moic": inv.portfolio_moic,
        "n_positions": len(inv.positions),
    }


def _investor_full(inv) -> dict:
    d = _investor_summary(inv)
    d["positions"] = [
        {"company": p.company, "stage": p.stage, "industry": p.industry,
         "commitment": p.commitment, "share": p.share, "current_value": p.current_value,
         "distributions": p.distributions, "deal_fee": p.deal_fee, "moic": p.moic}
        for p in inv.positions
    ]
    d["allocation_by_industry"] = _slices(inv.allocation_by_industry)
    d["allocation_by_stage"] = _slices(inv.allocation_by_stage)
    d["cashflow_timeline"] = _timeline(inv.cashflow_timeline)
    return d


def _find_investor(calc, name: str):
    inv = next((i for i in calc.investors if i.investor_name == name), None)
    if inv is None:
        raise HTTPException(status_code=404, detail=f"Investor '{name}' not found in this run.")
    return inv


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------

@router.post("/ingest")
async def ingest(
    upload: UploadFile = File(...),
    quarter_label: str = Form(...),
    as_of_date: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    uploads = Path(settings.output_dir) / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    dest = uploads / f"{secrets.token_hex(4)}_{Path(upload.filename or 'workbook.xlsx').name}"
    dest.write_bytes(await upload.read())

    cfg = await get_active_config(db)
    api_key = settings.llm_api_key
    base_url = cfg.base_url if cfg else settings.llm_base_url
    model = cfg.model if cfg else settings.llm_model
    analysis = await analyze_workbook(str(dest), api_key=api_key, base_url=base_url, model=model)

    out: dict = {"status": analysis.status, "workbook_path": str(dest),
                 "quarter_label": quarter_label, "as_of_date": as_of_date}
    if analysis.status == "ready":
        data, calc = await run_in_threadpool(lambda: _compute(WorkbookRef(workbook_path=str(dest))))
        out["counts"] = {"companies": len(data.deals),
                         "investors": len({c.investor_name for c in data.commitments}),
                         "commitments": len(data.commitments)}
        out["review_flags"] = data.review_flags
    elif analysis.status == "needs_confirmation":
        out["proposals"] = [
            {"sheet": p.sheet_name, "header_row_index": p.header_row_index,
             "required_fields": p.required_fields, "columns": p.columns,
             "proposed": p.proposed, "confidence": p.confidence, "unmapped": p.unmapped}
            for p in analysis.proposals
        ]
    else:
        out["error"] = analysis.error
    return out


@router.post("/ingest/confirm")
async def ingest_confirm(ref: WorkbookRef) -> dict:
    """Validate that the workbook loads with the confirmed mapping; return counts."""
    from engine import workbook
    try:
        data = await run_in_threadpool(lambda: workbook.load(ref.workbook_path, **_load_kwargs(ref)))
    except workbook.WorkbookContractError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {"status": "ready", "counts": {
        "companies": len(data.deals),
        "investors": len({c.investor_name for c in data.commitments}),
        "commitments": len(data.commitments)}, "review_flags": data.review_flags}


# ---------------------------------------------------------------------------
# Compute / reconcile / investor detail
# ---------------------------------------------------------------------------

@router.post("/compute")
async def compute_endpoint(ref: WorkbookRef) -> dict:
    from engine import validator
    try:
        data, calc = await run_in_threadpool(lambda: _compute(ref))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    recon = validator.reconcile(calc)
    return {
        "portfolio": _portfolio_dict(calc.portfolio),
        "investors": [_investor_summary(i) for i in calc.investors],
        "counts": {"companies": len(calc.portfolio.deal_metrics), "investors": len(calc.investors),
                   "commitments": len(data.commitments)},
        "reconciliation": {"all_clear": recon.all_clear, "n_flags": len(recon.flags)},
        "review_flags": data.review_flags,
        "residual_convention": calc.residual_convention,
    }


@router.post("/reconcile")
async def reconcile_endpoint(ref: WorkbookRef) -> dict:
    from engine import validator
    _, calc = await run_in_threadpool(lambda: _compute(ref))
    recon = validator.reconcile(calc)
    return {"all_clear": recon.all_clear, "checked": recon.checked,
            "skipped": recon.skipped, "flags": recon.to_dicts()}


@router.post("/reconcile/explain")
async def reconcile_explain(body: ExplainBody, db: AsyncSession = Depends(get_db)) -> dict:
    provider = await get_provider(db)
    return await run_in_threadpool(features.explain_reconciliation, provider, body.flag)


@router.post("/investor")
async def investor_detail(ref: InvestorRef) -> dict:
    _, calc = await run_in_threadpool(lambda: _compute(ref))
    return _investor_full(_find_investor(calc, ref.investor_name))


# ---------------------------------------------------------------------------
# Narrate / chat / report-builder
# ---------------------------------------------------------------------------

async def _fetch_web(db: AsyncSession, query: str | None, *, max_results: int = 5) -> dict | None:
    """Fetch Tavily web context for `query`, or None (no query / no key / failure).

    Returns None whenever web access is unavailable so callers degrade gracefully
    to the no-context path — the local-first default with zero egress.
    """
    if not query:
        return None
    key = await get_tavily_key(db)
    return await run_in_threadpool(web_search.search, key, query, max_results=max_results)


def _companies_query(companies: list[str], suffix: str) -> str:
    names = [c for c in companies if c][:3]
    return f"{' '.join(names)} {suffix}" if names else suffix


@router.post("/narrate")
async def narrate(body: NarrateBody, db: AsyncSession = Depends(get_db)) -> dict:
    _, calc = await run_in_threadpool(lambda: _compute(body))
    provider = await get_provider(db)
    if body.scope == "syndicate":
        web = None
        if body.use_web:
            query = body.web_query or _companies_query(
                [d.company for d in calc.portfolio.deal_metrics], "venture funding news")
            web = await _fetch_web(db, query)
        return await run_in_threadpool(
            features.narrate_syndicate, provider, calc.portfolio, len(calc.investors), web_context=web)
    if not body.investor_name:
        raise HTTPException(status_code=400, detail="investor_name is required for investor narrative.")
    inv = _find_investor(calc, body.investor_name)
    web = None
    if body.use_web:
        query = body.web_query or _companies_query(
            [p.company for p in inv.positions], "startup company recent news")
        web = await _fetch_web(db, query)
    return await run_in_threadpool(features.narrate_investor, provider, inv, calc.portfolio, web_context=web)


@router.post("/chat")
async def chat(body: ChatBody, db: AsyncSession = Depends(get_db)) -> dict:
    _, calc = await run_in_threadpool(lambda: _compute(body))
    if body.scope == "investor" and body.investor_name:
        figures = _investor_full(_find_investor(calc, body.investor_name))
    else:
        figures = {"portfolio": _portfolio_dict(calc.portfolio),
                   "investors": [_investor_summary(i) for i in calc.investors]}
    provider = await get_provider(db)
    web = await _fetch_web(db, body.question) if body.use_web else None
    return await run_in_threadpool(features.answer_question, provider, body.question, figures, web_context=web)


@router.post("/report-builder")
async def report_builder(body: ReportBuilderBody, db: AsyncSession = Depends(get_db)) -> dict:
    _, calc = await run_in_threadpool(lambda: _compute(body))
    available = {
        "industry": sorted({d.industry for d in calc.portfolio.deal_metrics if d.industry}),
        "stage": sorted({d.stage for d in calc.portfolio.deal_metrics if d.stage}),
        "status": sorted({d.status for d in calc.portfolio.deal_metrics if d.status}),
    }
    provider = await get_provider(db)
    result = await run_in_threadpool(features.build_report_filters, provider, body.request, available)
    result["available_filters"] = available
    return result


# ---------------------------------------------------------------------------
# Preview render (one investor PDF)
# ---------------------------------------------------------------------------

@router.post("/render")
async def render_preview(body: NarrateBody, db: AsyncSession = Depends(get_db)):
    if not body.investor_name:
        raise HTTPException(status_code=400, detail="investor_name is required.")
    _, calc = await run_in_threadpool(lambda: _compute(body))
    inv = _find_investor(calc, body.investor_name)
    narrative = None
    ai_skipped = False
    if body.narrative_override:
        narrative = body.narrative_override  # operator-authored; skip the LLM
    elif body.scope != "no_narrative":
        provider = await get_provider(db)
        r = await run_in_threadpool(features.narrate_investor, provider, inv, calc.portfolio)
        narrative, ai_skipped = r["narrative"], r["ai_skipped"]
    from engine import renderer
    out_dir = Path(settings.output_dir) / "_preview"
    try:
        pdf = await run_in_threadpool(
            renderer.render_investor_pdf, inv, out_dir, "preview",
            narrative=narrative, narrative_ai_skipped=ai_skipped,
            residual_convention=body.residual_convention,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Render failed: {exc}")
    return Response(content=Path(pdf).read_bytes(), media_type="application/pdf")


@router.post("/render/syndicate")
async def render_syndicate_preview(body: SyndicateRenderBody, db: AsyncSession = Depends(get_db)):
    """Regenerate and return the syndicate report PDF (operator download).

    Mirrors /render but at the fund level. scope='no_narrative' skips the LLM so
    the report renders deterministically (no provider needed).
    """
    try:
        _, calc = await run_in_threadpool(lambda: _compute(body))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    narrative = None
    ai_skipped = False
    if body.scope != "no_narrative":
        provider = await get_provider(db)
        r = await run_in_threadpool(features.narrate_syndicate, provider, calc.portfolio, len(calc.investors))
        narrative, ai_skipped = r["narrative"], r["ai_skipped"]
    from engine import renderer
    out_dir = Path(settings.output_dir) / "_preview"
    try:
        pdf = await run_in_threadpool(
            renderer.render_syndicate_pdf, calc.portfolio, out_dir, body.quarter_label,
            narrative=narrative, narrative_ai_skipped=ai_skipped,
            residual_convention=body.residual_convention,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Render failed: {exc}")
    fname = f"syndicate_report_{renderer._safe_filename(body.quarter_label)}.pdf"
    return Response(
        content=Path(pdf).read_bytes(), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------------------------------------------------------------------------
# Personalized email: AI draft + single custom send
# ---------------------------------------------------------------------------

class SendOneBody(WorkbookRef):
    investor_name: str
    to_email: str
    subject: str
    body: str
    quarter_label: str = "Statement"
    narrative_override: str | None = None  # attach a PDF rendered with this narrative


@router.post("/draft-email")
async def draft_email(body: NarrateBody, db: AsyncSession = Depends(get_db)) -> dict:
    """Draft a personalized email (subject + body) for one investor."""
    if not body.investor_name:
        raise HTTPException(status_code=400, detail="investor_name is required.")
    _, calc = await run_in_threadpool(lambda: _compute(body))
    inv = _find_investor(calc, body.investor_name)
    provider = await get_provider(db)
    web = None
    if body.use_web:
        query = body.web_query or _companies_query(
            [p.company for p in inv.positions], "startup company recent news")
        web = await _fetch_web(db, query)
    return await run_in_threadpool(features.draft_investor_email, provider, inv, calc.portfolio, web_context=web)


@router.post("/email/send-one")
async def email_send_one(body: SendOneBody) -> dict:
    """Send one custom email to one investor with their statement attached."""
    from ..report_email import send_report_email, smtp_configured
    if not smtp_configured():
        raise HTTPException(status_code=422, detail="SMTP is not configured in Settings.")
    if not body.to_email.strip():
        raise HTTPException(status_code=422, detail="A recipient email address is required.")
    try:
        _, calc = await run_in_threadpool(lambda: _compute(body))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    inv = _find_investor(calc, body.investor_name)
    from engine import renderer
    out_dir = Path(settings.output_dir) / "_preview"
    try:
        pdf = await run_in_threadpool(
            renderer.render_investor_pdf, inv, out_dir, body.quarter_label,
            narrative=body.narrative_override, residual_convention=body.residual_convention,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Render failed: {exc}")
    try:
        await run_in_threadpool(lambda: send_report_email(
            to=body.to_email.strip(), investor_name=body.investor_name,
            quarter=body.quarter_label, pdf_path=str(pdf), subject=body.subject, body=body.body,
        ))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Send failed: {exc}")
    return {"status": "sent", "to": body.to_email.strip(), "investor": body.investor_name}


# ---------------------------------------------------------------------------
# Research (web-grounded)
# ---------------------------------------------------------------------------

@router.post("/research")
async def research(body: ResearchBody, db: AsyncSession = Depends(get_db)) -> dict:
    """Ad-hoc web research: Tavily search → LLM synthesis with cited sources.

    Never 500s on a missing key — degrades to a deterministic note (web_used:false).
    """
    web = await _fetch_web(db, body.question, max_results=body.max_results)
    provider = await get_provider(db)
    return await run_in_threadpool(features.research, provider, body.question, web)


# ---------------------------------------------------------------------------
# Batch → zip
# ---------------------------------------------------------------------------

@router.post("/batch")
async def batch(body: BatchBody, background: BackgroundTasks, db: AsyncSession = Depends(get_db)) -> dict:
    job = BatchJob(status="queued", total=0, completed=0)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    from ..batch_service import run_batch
    background.add_task(
        run_batch, job.id,
        quarter_label=body.quarter_label, workbook_path=body.workbook_path,
        deal_columns=body.deal_columns, investor_columns=body.investor_columns,
        deal_header_row=body.deal_header_row, investor_header_row=body.investor_header_row,
        residual_convention=body.residual_convention, include_narratives=body.include_narratives,
    )
    return {"job_id": job.id}


@router.get("/batch/{job_id}")
async def batch_status(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    import json
    job = await db.get(BatchJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {
        "status": job.status, "total": job.total, "completed": job.completed,
        "failed_count": job.failed_count,
        "failures": json.loads(job.failures_json) if job.failures_json else [],
        "ai_skipped": job.ai_skipped, "zip_ready": bool(job.zip_path),
    }


@router.get("/batch/{job_id}/download")
async def batch_download(job_id: str, db: AsyncSession = Depends(get_db)):
    job = await db.get(BatchJob, job_id)
    if job is None or not job.zip_path or not Path(job.zip_path).exists():
        raise HTTPException(status_code=404, detail="Zip not ready.")
    return FileResponse(job.zip_path, media_type="application/zip",
                        filename=f"kstreet_reports_{job_id}.zip")


# ---------------------------------------------------------------------------
# Settings (LLM)
# ---------------------------------------------------------------------------

@router.get("/settings/llm")
async def get_llm_settings(db: AsyncSession = Depends(get_db)) -> dict:
    cfg = await get_active_config(db)
    return public_view(cfg, settings)


@router.put("/settings/llm")
async def put_llm_settings(body: LLMSettingsBody, db: AsyncSession = Depends(get_db)) -> dict:
    cfg = await upsert_config(db, provider=body.provider, base_url=body.base_url,
                             model=body.model, api_key=body.api_key,
                             tavily_api_key=body.tavily_api_key)
    return public_view(cfg, settings)


@router.post("/settings/llm/test")
async def test_llm_settings(body: LLMSettingsBody, db: AsyncSession = Depends(get_db)) -> dict:
    # If no key supplied, test with the saved key, else the .env default.
    api_key = body.api_key
    if not api_key:
        cfg = await get_active_config(db)
        if cfg and cfg.encrypted_key:
            from ..crypto import decrypt
            api_key = decrypt(cfg.encrypted_key)
        else:
            api_key = settings.llm_api_key
    return await run_in_threadpool(
        test_connection, provider=body.provider, base_url=body.base_url, model=body.model, api_key=api_key
    )


@router.post("/settings/tavily/test")
async def test_tavily_settings(body: TavilyTestBody, db: AsyncSession = Depends(get_db)) -> dict:
    # If no key supplied but one is saved, test with the saved (decrypted) key.
    api_key = body.api_key
    if not api_key:
        api_key = await get_tavily_key(db)
    return await run_in_threadpool(test_tavily, api_key=api_key)
