"""
Advisory reconciliation: flags surface gaps but never block; severity reflects
the residual convention; the flag list is the LLM-explainer contract.
"""
import pytest

from engine import validator
from engine.calculator import compute

from .conftest import commit_row, deal_row, wb


def _result(deal, commits=None, **compute_kw):
    return compute(wb([deal], commits or []), **compute_kw)


def test_all_clear_when_everything_ties():
    # Realized exit reconciles exactly under any convention.
    d = deal_row("EX", total_invested=100000, residual_value=0.0, status="Exit",
                 cashflows=[(2020, -100000.0), (2022, 150000.0)],
                 irr_provided=0.2247, moic_provided=1.5)
    commits = [commit_row("A", "EX", 100000)]
    recon = validator.reconcile(_result(d, commits))
    assert recon.all_clear is True
    assert recon.flags == []
    assert "passed" in recon.summary().lower()


def test_irr_gap_on_unrealized_is_info_under_year_end():
    d = deal_row("UN", total_invested=200000, residual_value=300000, status="Active",
                 cashflows=[(2020, -200000.0), (2022, 0.0)], irr_provided=0.05, moic_provided=1.5)
    recon = validator.reconcile(_result(d, [commit_row("A", "UN", 200000)]))
    irr_flags = [f for f in recon.flags if f.check == "irr"]
    assert irr_flags and irr_flags[0].severity == "info"
    assert irr_flags[0].provided_value == pytest.approx(0.05)
    assert recon.all_clear is False


def test_moic_gap_is_warn():
    d = deal_row("M", total_invested=100000, residual_value=120000, status="Active",
                 cashflows=[(2022, -100000.0)], moic_provided=2.0)  # ours = 1.2
    recon = validator.reconcile(_result(d, [commit_row("A", "M", 100000)]))
    moic_flags = [f for f in recon.flags if f.check == "moic"]
    assert moic_flags and moic_flags[0].severity == "warn"


def test_commitment_sum_flag_fires():
    d = deal_row("C", total_invested=100000, residual_value=100000,
                 cashflows=[(2022, -100000.0)])
    # Commitments only sum to 80k vs 100k total.
    recon = validator.reconcile(_result(d, [commit_row("A", "C", 80000)]))
    cs = [f for f in recon.flags if f.check == "commitment_sum"]
    assert cs and cs[0].severity == "warn"
    assert cs[0].gap == pytest.approx(-20000)


def test_skips_deals_with_no_provided_values():
    d = deal_row("NP", total_invested=100000, residual_value=120000, spv_code="NP-1",
                 cashflows=[(2022, -100000.0)])  # no irr_provided / moic_provided
    recon = validator.reconcile(_result(d, [commit_row("A", "NP", 100000)]))
    assert "NP-1" in recon.skipped
    assert recon.checked == 0


def test_to_dicts_is_serializable_contract():
    d = deal_row("M", total_invested=100000, residual_value=120000, status="Active",
                 spv_code="M-1", cashflows=[(2022, -100000.0)], moic_provided=2.0)
    recon = validator.reconcile(_result(d, [commit_row("A", "M", 100000)]))
    dicts = recon.to_dicts()
    assert dicts and set(dicts[0]) >= {
        "deal", "check", "our_value", "provided_value", "gap", "severity", "message",
        "stage", "industry", "status",
    }


def test_reconcile_never_raises_on_empty():
    recon = validator.reconcile(compute(wb([], [])))
    assert recon.all_clear is True
