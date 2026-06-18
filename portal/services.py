"""
Operator service layer — shared by the JSON API (routes/operator.py) and the
web dashboard (routes/operator_ui.py).

perform_generate() runs the engine, persists the Quarter, upserts Investor
records, and creates Statement rows so a published quarter is visible to
investors. perform_publish() flips a quarter to published.

Both raise HTTPException on conflicts so either caller can surface them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from engine import column_mapper, workbook

from .config import settings
from .models import AuditLog, Investor, Quarter, Statement

if TYPE_CHECKING:  # avoid importing the renderer (WeasyPrint) at module load
    from engine.runner import RunResult


# ---------------------------------------------------------------------------
# Column-mapping analysis (LLM) — runs before generation when headers mismatch
# ---------------------------------------------------------------------------

@dataclass
class SheetProposal:
    """A proposed column mapping for one sheet, for the operator to review/edit."""
    sheet_name: str
    required_fields: list[str]              # ordered canonical field names
    header_row_index: int                   # 1-based
    columns: list[tuple[int, str]]          # (col_index, header_text) for dropdowns
    proposed: dict[str, int]                # field -> col_index (-1 = unmapped)
    confidence: dict[str, float]            # field -> 0..1
    unmapped: list[str]


@dataclass
class AnalysisResult:
    status: str                             # "ready" | "needs_confirmation" | "unmappable"
    proposals: list[SheetProposal] = field(default_factory=list)
    error: str | None = None


# sheet name -> (ordered field list, descriptions) for the two required sheets
_SHEET_FIELDS = {
    workbook.DEAL_SHEET: column_mapper.DEAL_FIELD_DESCRIPTIONS,
    workbook.INVESTOR_SHEET: column_mapper.INVESTOR_FIELD_DESCRIPTIONS,
}


def _build_proposal(
    sheet: str, fields: list[str], rows: list[list], sm: column_mapper.SheetMapping
) -> SheetProposal:
    hr = sm.header_row_index if 1 <= sm.header_row_index <= len(rows) else 1
    header_cells = rows[hr - 1] if rows else []
    columns = [(i, str(c)) for i, c in enumerate(header_cells)]
    proposed_idx = {m.field: m.source_column_index for m in sm.mappings}
    conf = {m.field: m.confidence for m in sm.mappings}
    return SheetProposal(
        sheet_name=sheet,
        required_fields=fields,
        header_row_index=hr,
        columns=columns,
        proposed={f: proposed_idx.get(f, -1) for f in fields},
        confidence={f: conf.get(f, 0.0) for f in fields},
        unmapped=[f for f in fields if proposed_idx.get(f, -1) < 0],
    )


async def analyze_workbook(
    workbook_path: str, *, api_key: str | None, base_url: str | None, model: str
) -> AnalysisResult:
    """
    Decide whether the workbook can be parsed as-is (alias matching on the default
    header rows), needs an LLM column mapping (and operator confirmation), or can't
    be mapped (provider unconfigured / LLM error). The provider is "configured" if
    an API key OR a base URL override is present (local endpoints need no key).
    """
    # A clean default load (alias matching) means we're ready — no mapping needed.
    try:
        await run_in_threadpool(workbook.load, workbook_path)
        return AnalysisResult(status="ready")
    except workbook.WorkbookContractError:
        pass

    peek = await run_in_threadpool(workbook.peek_sheets, workbook_path)

    if not api_key and not base_url:
        return AnalysisResult(
            status="unmappable",
            error=(
                "The workbook columns don't match the expected fields. Configure an LLM "
                "endpoint (base URL + API key, or a local server) in Settings to map them "
                "automatically, or rename the workbook headers to match the contract."
            ),
        )

    effective_base_url = base_url or settings.llm_base_url
    proposals: list[SheetProposal] = []
    try:
        for sheet, descriptions in _SHEET_FIELDS.items():
            fields = list(descriptions)
            rows = peek.get(sheet, [])
            sm = await run_in_threadpool(
                column_mapper.propose_mapping,
                sheet,
                rows,
                descriptions,
                api_key=api_key,
                base_url=effective_base_url,
                model=model,
            )
            proposals.append(_build_proposal(sheet, fields, rows, sm))
    except column_mapper.ColumnMappingError as exc:
        return AnalysisResult(status="unmappable", error=str(exc))

    return AnalysisResult(status="needs_confirmation", proposals=proposals)


async def perform_generate(
    db: AsyncSession,
    *,
    workbook_path: str,
    quarter_label: str,
    as_of_date: str,
    deal_columns: dict[str, int] | None = None,
    investor_columns: dict[str, int] | None = None,
    deal_header_row: int = workbook.DEAL_HEADER_ROW,
    investor_header_row: int = workbook.INVESTOR_HEADER_ROW,
    residual_convention: str = "year_end",
) -> tuple[Quarter | None, "RunResult"]:
    """
    Run a full reporting generation.

    On engine success: persist the Quarter (unpublished), upsert Investors by
    email, and create one Statement per generated PDF. Returns (quarter, result).
    On engine failure (validation/workbook contract): no DB writes; returns
    (None, result) — the caller surfaces result.error / validation_failures.

    The optional column-mapping params apply a confirmed LLM mapping; when unset,
    the engine matches columns by exact header name (today's behavior).

    Raises HTTPException(409) if the quarter label is already published.
    """
    # Imported lazily so the renderer (WeasyPrint) is not pulled in until a real
    # generation runs — keeps the API/compute paths importable without it.
    from engine import run as engine_run

    # WeasyPrint rendering of N statements is blocking and multi-second —
    # run it off the event loop so the server stays responsive.
    result = await run_in_threadpool(
        engine_run,
        workbook_path,
        settings.output_dir,
        quarter_label,
        deal_columns=deal_columns,
        investor_columns=investor_columns,
        deal_header_row=deal_header_row,
        investor_header_row=investor_header_row,
        residual_convention=residual_convention,
    )
    if not result.success:
        return None, result

    mapped = deal_columns is not None or investor_columns is not None

    # Resolve the quarter by its unique label (idempotent re-runs).
    existing = await db.execute(select(Quarter).where(Quarter.label == quarter_label))
    quarter = existing.scalar_one_or_none()
    if quarter is not None:
        if quarter.is_published:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Quarter '{quarter_label}' is already published and cannot be "
                    "regenerated. Create a new quarter label instead."
                ),
            )
        # Regenerate an unpublished quarter: clear its prior statements first.
        await db.execute(delete(Statement).where(Statement.quarter_id == quarter.id))
        quarter.as_of_date = as_of_date
        quarter.workbook_path = workbook_path
        quarter.syndicate_pdf_path = result.syndicate_pdf_path
    else:
        quarter = Quarter(
            label=quarter_label,
            as_of_date=as_of_date,
            workbook_path=workbook_path,
            syndicate_pdf_path=result.syndicate_pdf_path,
        )
        db.add(quarter)
    await db.flush()  # assign quarter.id

    # Upsert investors and create statement rows from the engine's mapping.
    # The real workbook carries no email column, so match by email when present
    # and otherwise by name (emailless investors are PDF-only — no portal login).
    for entry in result.statements:
        email = entry["email"]
        name = entry["name"]

        if email:
            inv_res = await db.execute(select(Investor).where(Investor.email == email))
        else:
            inv_res = await db.execute(select(Investor).where(Investor.name == name))
        investor = inv_res.scalar_one_or_none()
        if investor is None:
            investor = Investor(name=name, email=email, is_active=True)
            db.add(investor)
            await db.flush()  # assign investor.id; visible to later same-key lookups
        else:
            investor.name = name  # keep the display name current

        db.add(Statement(
            investor_id=investor.id,
            quarter_id=quarter.id,
            pdf_path=entry["pdf_path"],
        ))

    detail = result.summary.to_plain_english()
    if mapped:
        detail = "[columns auto-mapped via LLM — review before publishing]\n" + detail
    db.add(AuditLog(
        action="generate",
        actor="operator",
        quarter_id=quarter.id,
        detail=detail,
    ))
    await db.commit()
    await db.refresh(quarter)
    return quarter, result


async def perform_publish(db: AsyncSession, quarter_id: str) -> Quarter:
    """
    Publish a quarter, granting investor access. Irreversible.

    Raises HTTPException(404) if not found, (409) if already published.
    """
    res = await db.execute(select(Quarter).where(Quarter.id == quarter_id))
    quarter = res.scalar_one_or_none()
    if not quarter:
        raise HTTPException(status_code=404, detail="Quarter not found.")
    if quarter.is_published:
        raise HTTPException(status_code=409, detail="Quarter is already published.")

    quarter.is_published = True
    quarter.published_at = datetime.now(timezone.utc)
    db.add(AuditLog(action="publish", actor="operator", quarter_id=quarter.id))
    await db.commit()
    await db.refresh(quarter)
    return quarter
