"""
Generate a sample K Street reporting workbook in the REAL shape.

The real workbook has the deal sheet's headers on row 4 (with a blank column A
and three junk rows above), a yearly cash-flow block (integer year headers), and
an investor sheet with verbose headers, no email column, and messy multi-values.
Provided IRR/MOIC are derived from the engine (year-end convention) so a default
run reconciles cleanly.

Usage:
    python scripts/make_sample_workbook.py                  # -> sample_workbook.xlsx
    python scripts/make_sample_workbook.py out.xlsx
    python scripts/make_sample_workbook.py bad.xlsx --break-moic
        # perturbs one deal's provided MOIC so reconciliation raises a warn flag
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl  # noqa: E402

from engine import calculator, workbook  # noqa: E402

YEARS = list(range(2020, 2024))  # dense block 2020..2023

# (company, spv, stage, industry, status, invested, residual, {year: cashflow})
DEALS = [
    ("Helios Robotics", "HEL-1", "Series A", "Robotics", "Active",
     500_000.0, 700_000.0, {2020: -500_000.0}),
    ("Pampas Bio", "PAM-1", "Seed", "Healthtech", "Exit",
     300_000.0, 0.0, {2020: -300_000.0, 2022: 360_000.0}),
    ("Northwind AI", "NOR-1", "Series B", "AI", "Active",
     800_000.0, 1_200_000.0, {2020: -800_000.0}),
]

# (investor, company, commitment, entity_type, status)
COMMITMENTS = [
    ("Alice Chen", "Helios Robotics", 200_000.0, "Individual", "Active"),
    ("Bob Romero", "Helios Robotics", 150_000.0, "LLC", "Active"),
    ("Carol Singh", "Helios Robotics", 150_000.0, "Trust", "Active"),
    ("Alice Chen", "Pampas Bio", 100_000.0, "Individual", "Active"),
    ("Dan Whitfield", "Pampas Bio", 200_000.0, "LLC,Individual", "Inactive_Dropped,Active"),
    ("Bob Romero", "Northwind AI", 300_000.0, "LLC", "Active"),
    ("Carol Singh", "Northwind AI", 250_000.0, "Trust", "Active"),
    ("Dan Whitfield", "Northwind AI", 250_000.0, "SD IRA", "Active"),
]

DEAL_HEADERS_R4 = [
    "", "Company Name (Clean)", "Investment Stage", "SPV Code", "Industry",
    "Company Status", "Investment amount", *YEARS, "Residual Value", "IRR", "MOIC",
]
INV_HEADERS = [
    "Investor (from Capital Commitments)", "Investment Amount", "Company (from Deal)",
    "Security Type (from Deal)", "Entity Type (from Investing Entity) (from Capital Commitments)",
    "Status (from Investing Entity) (from Capital Commitments)",
    "Deal Fee Amount (from Capital Commitments)", "Deal Total Investment Amount (from Deal)",
    "% of Entity (from Taxes K1s)", "Industry",
]


def _provided_metrics() -> dict[str, tuple[float, float]]:
    deals = [
        workbook.DealRow(
            company=c, spv_code=spv, stage=st, industry=ind, company_status=stat,
            total_invested=inv, residual_value=res,
            cashflows=[workbook.YearCashflow(year=y, amount=cf.get(y, 0.0)) for y in YEARS],
        )
        for (c, spv, st, ind, stat, inv, res, cf) in DEALS
    ]
    result = calculator.compute(workbook.WorkbookData(
        deals=deals, commitments=[], workbook_path="(generated)",
        sheet_names=[workbook.DEAL_SHEET, workbook.INVESTOR_SHEET],
    ))
    return {m.company: (m.irr_computed or 0.0, m.moic_computed) for m in result.portfolio.deal_metrics}


def build(out_path: Path, break_moic: bool = False) -> None:
    provided = _provided_metrics()
    industries = {c: ind for (c, _, _, ind, *_rest) in DEALS}
    totals = {c: inv for (c, _, _, _, _, inv, *_rest) in DEALS}

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    ws = wb.create_sheet(workbook.DEAL_SHEET)
    ws.append([])
    ws.append(["", "IRR by Investment"])
    ws.append([""])
    ws.append(DEAL_HEADERS_R4)
    for idx, (c, spv, st, ind, stat, inv, res, cf) in enumerate(DEALS):
        irr, moic = provided[c]
        if break_moic and idx == 0:
            moic += 0.5  # deliberate mismatch → reconciliation warn flag
        ws.append(["", c, st, spv, ind, stat, inv,
                   *[cf.get(y, 0.0) for y in YEARS], res, irr, moic])

    wsi = wb.create_sheet(workbook.INVESTOR_SHEET)
    wsi.append(INV_HEADERS)
    for inv_name, company, amount, entity, status in COMMITMENTS:
        wsi.append([
            inv_name, amount, company, "SAFE", entity, status,
            round(amount * 0.0025, 2), totals[company], amount / totals[company],
            industries[company],
        ])

    wb.save(out_path)
    state = "BROKEN (reconciliation warn)" if break_moic else "clean"
    print(f"Wrote {out_path} — {state}: {len(DEALS)} deals, {len(COMMITMENTS)} commitments.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0]) if args else Path("sample_workbook.xlsx")
    build(out, break_moic="--break-moic" in sys.argv[1:])
