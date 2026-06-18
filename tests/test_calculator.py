"""
Unit tests for the financial engine: true XIRR from dated cash flows, straight
proration (no fee/carry netting), MOIC, allocation, and exit handling.
"""
import pytest

from engine import calculator
from engine.calculator import _xirr_annual, compute

from .conftest import commit_row, deal_row, wb


# ---------------------------------------------------------------------------
# XIRR
# ---------------------------------------------------------------------------

def test_xirr_annual_simple():
    # -100 then +150 one year later → 50%.
    assert _xirr_annual([-100, 150]) == pytest.approx(0.50, abs=1e-6)


def test_xirr_annual_unsolvable_returns_none():
    assert _xirr_annual([0, 0]) is None
    assert _xirr_annual([-100, -100]) is None   # no sign change
    assert _xirr_annual([100]) is None


def test_round_trip_exit_is_zero():
    """Invest -800k, residual 800k → IRR ≈ 0 (the PCA-1 pattern)."""
    d = deal_row("PCA", total_invested=800000, residual_value=800000,
                 status="Exit", cashflows=[(2020, -800000.0), (2023, 0.0)])
    res = compute(wb([d], []))
    dm = res.portfolio.deal_metrics[0]
    assert dm.irr_computed == pytest.approx(0.0, abs=1e-6)
    assert dm.moic_computed == pytest.approx(1.0)


def test_realized_exit_irr_from_dated_flows():
    """Realized distribution dates are convention-independent."""
    d = deal_row("EX", total_invested=100000, residual_value=0.0, status="Exit",
                 cashflows=[(2020, -100000.0), (2022, 150000.0)])
    ye = compute(wb([d], [])).portfolio.deal_metrics[0]
    ao = compute(wb([d], []), residual_convention="as_of").portfolio.deal_metrics[0]
    # [-100k, 0, +150k] over 2 years → 1.5^(1/2)-1 ≈ 0.2247.
    assert ye.irr_computed == pytest.approx(0.2247, abs=1e-3)
    # No residual, so the convention does not change the answer.
    assert ao.irr_computed == pytest.approx(ye.irr_computed, abs=1e-3)
    assert ye.moic_computed == pytest.approx(1.5)


def test_residual_convention_shifts_unrealized_irr():
    """year_end overstates unrealized IRR vs an earlier as-of valuation date."""
    from datetime import date
    d = deal_row("UN", total_invested=200000, residual_value=300000, status="Active",
                 cashflows=[(2020, -200000.0), (2022, 0.0)])
    ye = compute(wb([d], [])).portfolio.deal_metrics[0].irr_computed
    ao = compute(wb([d], []), residual_convention="as_of",
                 as_of_date=date(2021, 6, 30)).portfolio.deal_metrics[0].irr_computed
    assert ye is not None and ao is not None
    assert ao > ye  # a shorter holding period to mid-2021 implies a higher IRR


# ---------------------------------------------------------------------------
# Straight proration (no fee / carry)
# ---------------------------------------------------------------------------

def test_share_is_commitment_over_total():
    d = deal_row("Co", total_invested=100000, residual_value=120000,
                 cashflows=[(2022, -100000.0)])
    commits = [commit_row("A", "Co", 30000), commit_row("B", "Co", 70000)]
    res = compute(wb([d], commits))
    shares = {i.investor_name: i.positions[0].share for i in res.investors}
    assert shares["A"] == pytest.approx(0.30)
    assert shares["B"] == pytest.approx(0.70)
    assert sum(p.share for i in res.investors for p in i.positions) == pytest.approx(1.0)


def test_no_fee_or_carry_netting_paid_in_equals_commitment():
    d = deal_row("Co", total_invested=100000, residual_value=120000,
                 cashflows=[(2022, -100000.0)])
    # deal_fee is disclosed but must NOT reduce paid-in.
    res = compute(wb([d], [commit_row("A", "Co", 10000, deal_fee=500.0)]))
    inv = res.investors[0]
    assert inv.total_paid_in == pytest.approx(10000.0)  # not 9,500
    assert inv.positions[0].deal_fee == pytest.approx(500.0)


def test_moic_formula():
    d = deal_row("Co", total_invested=100000, residual_value=120000,
                 cashflows=[(2022, -100000.0)])
    res = compute(wb([d], [commit_row("A", "Co", 10000)]))
    inv = res.investors[0]
    expected = (inv.total_current_value + inv.total_distributions) / inv.total_paid_in
    assert inv.portfolio_moic == pytest.approx(expected)
    assert inv.total_current_value == pytest.approx(0.10 * 120000)


# ---------------------------------------------------------------------------
# Single-holding + allocation
# ---------------------------------------------------------------------------

def test_single_holding_no_divide_by_zero():
    d = deal_row("Solo", total_invested=50000, residual_value=80000, industry="Fintech",
                 stage="Seed", cashflows=[(2022, -50000.0)])
    res = compute(wb([d], [commit_row("A", "Solo", 50000)]))
    inv = res.investors[0]
    assert len(inv.allocation_by_industry) == 1
    assert inv.allocation_by_industry[0].pct == pytest.approx(1.0)
    assert inv.allocation_by_industry[0].label == "Fintech"


def test_allocation_groups_and_aliases_industries():
    deals = [
        deal_row("A", total_invested=100, residual_value=100, industry="Consumer Products",
                 cashflows=[(2022, -100.0)]),
        deal_row("B", total_invested=100, residual_value=100, industry="Consumer",
                 cashflows=[(2022, -100.0)]),
        deal_row("C", total_invested=100, residual_value=200, industry="Fintech",
                 cashflows=[(2022, -100.0)]),
    ]
    res = compute(wb(deals, []))
    labels = {s.label: s for s in res.portfolio.allocation_by_industry}
    # "Consumer Products" and "Consumer" collapse to one slice with count 2.
    assert "Consumer" in labels and labels["Consumer"].count == 2
    assert labels["Consumer"].amount == pytest.approx(200)


# ---------------------------------------------------------------------------
# Portfolio aggregation + per-investor summed timeline
# ---------------------------------------------------------------------------

def test_portfolio_totals_and_summed_timeline_irr():
    deals = [
        deal_row("Co1", total_invested=50000, residual_value=60000,
                 cashflows=[(2020, -50000.0), (2022, 0.0)]),
        deal_row("Co2", total_invested=80000, residual_value=90000,
                 cashflows=[(2020, -80000.0), (2022, 0.0)]),
    ]
    commits = [commit_row("A", "Co1", 50000), commit_row("A", "Co2", 80000)]
    res = compute(wb(deals, commits))
    assert res.portfolio.total_invested == pytest.approx(130000)
    assert res.portfolio.total_current_value == pytest.approx(150000)
    inv = res.investors[0]
    assert len(inv.positions) == 2
    assert inv.portfolio_irr is not None  # solved from the merged 2-deal timeline


def test_cents_reconcile():
    d = deal_row("Co", total_invested=100000, residual_value=100000,
                 cashflows=[(2022, -100000.0)])
    commits = [commit_row("A", "Co", 60000.55), commit_row("B", "Co", 39999.45)]
    res = compute(wb([d], commits))
    assert res.deal_commitment_totals["Co"] == pytest.approx(100000.0)


def test_safe_irr_backcompat_shim():
    assert calculator._safe_irr([-100, 150]) == pytest.approx(0.50, abs=1e-6)
    assert calculator._safe_irr([0, 0]) == 0.0
