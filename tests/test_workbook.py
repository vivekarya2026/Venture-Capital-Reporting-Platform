"""
Ingest-contract tests for the real workbook shape: row-4 headers, an integer
year block, optional email, messy multi-value handling, and cents preservation.
"""
from __future__ import annotations

import pytest

from engine import workbook

from .conftest import write_real_shape_workbook


def test_loads_real_shape(tmp_path):
    p = tmp_path / "wb.xlsx"
    facts = write_real_shape_workbook(p)
    data = workbook.load(p)
    assert len(data.deals) == facts["deals"]
    assert len(data.commitments) == facts["commitments"]
    assert {c.investor_name for c in data.commitments} == {"Investor 1", "Investor 2"}


def test_header_row_four_and_fields(tmp_path):
    p = tmp_path / "wb.xlsx"
    write_real_shape_workbook(p)
    data = workbook.load(p)
    alpha = next(d for d in data.deals if d.company == "Alpha")
    assert alpha.stage == "Series A"
    assert alpha.industry == "Fintech"
    assert alpha.spv_code == "ALP-1"
    assert alpha.company_status == "Exit"
    assert alpha.is_exit is True
    assert alpha.total_invested == 100000.0
    assert alpha.irr_provided == pytest.approx(0.2247)
    assert alpha.moic_provided == pytest.approx(1.5)


def test_year_block_detected_as_cashflows(tmp_path):
    p = tmp_path / "wb.xlsx"
    write_real_shape_workbook(p)
    data = workbook.load(p)
    alpha = next(d for d in data.deals if d.company == "Alpha")
    cf = {c.year: c.amount for c in alpha.cashflows}
    assert set(cf) == {2020, 2021, 2022}
    assert cf[2020] == -100000.0 and cf[2022] == 150000.0


def test_missing_email_is_tolerated(tmp_path):
    p = tmp_path / "wb.xlsx"
    write_real_shape_workbook(p)
    data = workbook.load(p)
    assert all(c.email is None for c in data.commitments)


def test_messy_multi_values_split_and_flagged(tmp_path):
    p = tmp_path / "wb.xlsx"
    write_real_shape_workbook(p)
    data = workbook.load(p)
    inv2 = next(c for c in data.commitments if c.investor_name == "Investor 2")
    assert inv2.status_values == ["Inactive_Dropped", "Active"]
    assert inv2.entity_type_values == ["LLC", "Individual"]
    assert inv2.is_active is True  # "Active" token present → still gets a statement
    assert inv2.review_flags  # row carries non-fatal review flags
    # Surfaced at the workbook level for the operator.
    assert any(f["field"] == "status" for f in data.review_flags)
    assert any(f["field"] == "entity_type" for f in data.review_flags)


def test_cents_preserved(tmp_path):
    p = tmp_path / "wb.xlsx"
    facts = write_real_shape_workbook(p)
    data = workbook.load(p)
    inv1_alpha = next(
        c for c in data.commitments if c.investor_name == "Investor 1" and c.company == "Alpha"
    )
    assert inv1_alpha.commitment == pytest.approx(60000.55)
    alpha_sum = sum(c.commitment for c in data.commitments if c.company == "Alpha")
    assert alpha_sum == pytest.approx(facts["alpha_total"])  # cents reconcile to the dollar


def test_missing_required_column_raises(tmp_path):
    import openpyxl
    p = tmp_path / "bad.xlsx"
    wb_ = openpyxl.Workbook()
    wb_.remove(wb_.active)
    ws = wb_.create_sheet(workbook.DEAL_SHEET)
    for _ in range(3):
        ws.append([""])
    ws.append(["", "Investment Stage", "SPV Code"])  # no company / invested / residual
    wb_.create_sheet(workbook.INVESTOR_SHEET).append(["Investor (from Capital Commitments)"])
    with pytest.raises(workbook.WorkbookContractError):
        workbook.load(p)


def test_peek_sheets_returns_header_row(tmp_path):
    p = tmp_path / "wb.xlsx"
    write_real_shape_workbook(p)
    peek = workbook.peek_sheets(p)
    assert workbook.DEAL_SHEET in peek and workbook.INVESTOR_SHEET in peek
    # Deal headers live on row 4 (index 3).
    assert "Company Name (Clean)" in [str(c) for c in peek[workbook.DEAL_SHEET][3]]
