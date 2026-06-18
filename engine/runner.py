"""
Top-level orchestrator: workbook → compute → reconcile (advisory) → render → audit.

Reconciliation is advisory: flags are surfaced but never block generation. The
caller decides what to do with them. Per-investor render failures are isolated.

Usage:
    from engine import run
    result = run("/path/to/workbook.xlsx", "/path/to/output", quarter_label="Q4 2025")
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from . import audit, calculator, validator, workbook


@dataclass
class RunResult:
    success: bool
    run_id: str
    summary: audit.RunSummary
    summary_path: Path | None = None
    error: str | None = None
    statements: list[dict] = field(default_factory=list)
    syndicate_pdf_path: str | None = None
    # Advisory reconciliation + data-quality review surfaced to the operator.
    reconciliation_flags: list[dict] = field(default_factory=list)
    review_flags: list[dict] = field(default_factory=list)
    residual_convention: str = calculator.DEFAULT_RESIDUAL_CONVENTION
    # Computed metrics, for callers that persist or narrate (not serialized to JSON).
    calc: calculator.CalculationResult | None = None


def run(
    workbook_path: str | Path,
    output_dir: str | Path,
    quarter_label: str = "Q? 20??",
    *,
    deal_columns: dict[str, int] | None = None,
    investor_columns: dict[str, int] | None = None,
    deal_header_row: int = workbook.DEAL_HEADER_ROW,
    investor_header_row: int = workbook.INVESTOR_HEADER_ROW,
    residual_convention: str = calculator.DEFAULT_RESIDUAL_CONVENTION,
    as_of_date: date | None = None,
    investor_narratives: dict | None = None,
    syndicate_narrative: dict | None = None,
) -> RunResult:
    """
    Execute a full reporting run.

    A workbook-contract violation is the only hard failure (success=False, no
    PDFs). Reconciliation flags do NOT fail the run — they are returned for the
    operator to review. The optional column-mapping params apply a confirmed LLM
    mapping. Narratives, when supplied, are injected into the rendered PDFs.
    """
    run_id = secrets.token_hex(6)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Parse workbook
    try:
        data = workbook.load(
            workbook_path,
            deal_columns=deal_columns,
            investor_columns=investor_columns,
            deal_header_row=deal_header_row,
            investor_header_row=investor_header_row,
        )
    except workbook.WorkbookContractError as exc:
        return RunResult(
            success=False,
            run_id=run_id,
            summary=_empty_summary(run_id, str(workbook_path), quarter_label, str(output_dir)),
            error=str(exc),
        )

    # 2. Compute financials
    calc_result = calculator.compute(
        data, residual_convention=residual_convention, as_of_date=as_of_date
    )

    # 3. Reconcile — advisory only, never blocks
    recon = validator.reconcile(calc_result)

    # 4. Render PDFs (imported here so compute/reconcile don't require WeasyPrint)
    from . import renderer
    render_result = renderer.render_all(
        investors=calc_result.investors,
        portfolio=calc_result.portfolio,
        output_dir=output_dir,
        quarter_label=quarter_label,
        investor_narratives=investor_narratives,
        syndicate_narrative=syndicate_narrative,
        residual_convention=residual_convention,
    )

    # 5. Write audit log
    summary = audit.RunSummary.build(
        run_id=run_id,
        workbook_path=str(workbook_path),
        quarter_label=quarter_label,
        reconciliation=recon,
        render=render_result,
        output_dir=output_dir,
        review_flags=data.review_flags,
        residual_convention=residual_convention,
    )
    summary_path = audit.write(summary, output_dir)

    return RunResult(
        success=True,
        run_id=run_id,
        summary=summary,
        summary_path=summary_path,
        statements=render_result.investor_index,
        syndicate_pdf_path=str(render_result.syndicate_pdf) if render_result.syndicate_pdf else None,
        reconciliation_flags=recon.to_dicts(),
        review_flags=data.review_flags,
        residual_convention=residual_convention,
        calc=calc_result,
    )


def _empty_summary(run_id: str, workbook_path: str, quarter_label: str, output_dir: str) -> audit.RunSummary:
    return audit.RunSummary(
        run_id=run_id,
        timestamp_utc="",
        workbook_path=workbook_path,
        quarter_label=quarter_label,
        investors_generated=0,
        investors_failed=[],
        syndicate_report_generated=False,
        reconciliation_all_clear=False,
        reconciliation_flags=[],
        review_flags=[],
        residual_convention=calculator.DEFAULT_RESIDUAL_CONVENTION,
        output_dir=output_dir,
    )
