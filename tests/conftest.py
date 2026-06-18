"""
Shared test fixtures and factories for the numbers spine.

Two flavors:
  - row factories (deal_row / commit_row / wb) build engine dataclasses directly
    for fast, weasyprint-free unit tests of the calculator and validator;
  - write_real_shape_workbook() emits a structurally faithful .xlsx (blank
    column A, deal headers on row 4, an integer year block, no email column,
    messy multi-values) for the ingest tests.
"""
from __future__ import annotations

import openpyxl

from engine import workbook


# ---------------------------------------------------------------------------
# Dataclass factories (no Excel)
# ---------------------------------------------------------------------------

def deal_row(
    company: str,
    *,
    total_invested: float,
    residual_value: float,
    cashflows: list[tuple[int, float]],
    stage: str = "Seed",
    industry: str = "Tech",
    spv_code: str = "",
    status: str = "Active",
    irr_provided: float | None = None,
    moic_provided: float | None = None,
) -> workbook.DealRow:
    # Densify into a consecutive-year series (zero-filled gaps), mirroring the
    # real workbook's dense 2013..2025 block, so the equal-annual IRR is correct.
    by_year = dict(cashflows)
    lo, hi = min(by_year), max(by_year)
    dense = [workbook.YearCashflow(year=y, amount=by_year.get(y, 0.0)) for y in range(lo, hi + 1)]
    return workbook.DealRow(
        company=company,
        spv_code=spv_code,
        stage=stage,
        industry=industry,
        company_status=status,
        total_invested=total_invested,
        residual_value=residual_value,
        cashflows=dense,
        irr_provided=irr_provided,
        moic_provided=moic_provided,
    )


def commit_row(
    investor: str, company: str, amount: float, **kw
) -> workbook.InvestorCommitmentRow:
    return workbook.InvestorCommitmentRow(
        investor_name=investor, company=company, commitment=amount, **kw
    )


def wb(deals, commitments) -> workbook.WorkbookData:
    return workbook.WorkbookData(
        deals=deals,
        commitments=commitments,
        workbook_path="(test)",
        sheet_names=[workbook.DEAL_SHEET, workbook.INVESTOR_SHEET],
    )


# ---------------------------------------------------------------------------
# Real-shape workbook writer
# ---------------------------------------------------------------------------

_INV_HEADERS = [
    "Investor (from Capital Commitments)",
    "Investment Amount",
    "Company (from Deal)",
    "Security Type (from Deal)",
    "Entity Type (from Investing Entity) (from Capital Commitments)",
    "Status (from Investing Entity) (from Capital Commitments)",
    "Deal Fee Amount (from Capital Commitments)",
    "Deal Total Investment Amount (from Deal)",
    "% of Entity (from Taxes K1s)",
    "Industry",
]


def write_real_shape_workbook(path) -> dict:
    """Write a faithful mini workbook and return the expected facts for assertions."""
    wb_ = openpyxl.Workbook()
    wb_.remove(wb_.active)

    # --- Deal sheet: blank col A, junk rows 1-3, headers on row 4, years 2020-2022 ---
    ws = wb_.create_sheet(workbook.DEAL_SHEET)
    ws.append([])
    ws.append(["", "IRR by Investment"])
    ws.append([""])
    ws.append([
        "", "Company Name (Clean)", "Investment Stage", "SPV Code", "Industry",
        "Company Status", "Investment amount", 2020, 2021, 2022,
        "Residual Value", "IRR", "MOIC",
    ])
    # Alpha: realized exit (-100k 2020, +150k 2022), residual 0.
    ws.append(["", "Alpha", "Series A", "ALP-1", "Fintech", "Exit",
               100000.0, -100000.0, 0.0, 150000.0, 0.0, 0.2247, 1.5])
    # Beta: unrealized (-200k 2020), residual 260k. Provided IRR low (as-of dated).
    ws.append(["", "Beta", "Seed", "BET-1", "Climatetech", "Active",
               200000.0, -200000.0, 0.0, 0.0, 260000.0, 0.05, 1.3])

    # --- Investor sheet: headers on row 1, NO email column, messy values ---
    wsi = wb_.create_sheet(workbook.INVESTOR_SHEET)
    wsi.append(_INV_HEADERS)
    # Investor 1: two holdings (Alpha 60000.55 + Beta 200000), clean.
    wsi.append(["Investor 1", 60000.55, "Alpha", "SAFE", "Individual", "Active",
                500.0, 100000.0, 0.6000055, "Fintech"])
    wsi.append(["Investor 1", 200000.0, "Beta", "SAFE", "Individual", "Active",
                1000.0, 200000.0, 1.0, "Climatetech"])
    # Investor 2: single holding (Alpha 39999.45), messy status + entity.
    wsi.append(["Investor 2", 39999.45, "Alpha", "Preferred Equity",
                "LLC,Individual", "Inactive_Dropped,Active",
                300.0, 100000.0, 0.3999945, "Fintech"])

    wb_.save(path)
    return {
        "deals": 2,
        "commitments": 3,
        "investors": 2,
        "alpha_total": 100000.0,
        "beta_total": 200000.0,
        "alpha_cents_sum": 60000.55 + 39999.45,  # == 100000.0
    }
