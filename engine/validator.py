"""
Reconciliation (advisory).

Compares our recomputed figures against the values the source sheet provides and
surfaces any gaps as flags. This NEVER blocks a run: reports still generate, with
the flags shown for operator review and explained in plain English by the LLM
reconciliation-explainer (which consumes `ReconciliationResult.to_dicts()`).

Checks:
  1. Per deal: recomputed IRR vs the sheet's provided IRR (skipped if absent).
  2. Per deal: recomputed MOIC vs the sheet's provided MOIC (skipped if absent).
  3. Per deal: sum of investor commitments vs the deal's total invested.

Severity:
  - Under the 'year_end' residual convention, an unrealized (Active) deal's IRR is
    expected to differ from the sheet (which dates the residual to the valuation
    date). Those IRR gaps are tagged 'info'. Realized-deal IRR gaps and all MOIC
    or commitment gaps are 'warn'.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .calculator import CalculationResult

IRR_TOLERANCE = 0.005       # ±0.5 percentage points
MOIC_TOLERANCE = 0.01       # ±0.01x
COMMITMENT_TOLERANCE = 1.0  # $1


@dataclass
class ReconciliationFlag:
    deal: str
    check: str                      # "irr" | "moic" | "commitment_sum"
    our_value: float
    provided_value: float | None
    gap: float
    gap_pct: float | None
    severity: str                   # "info" | "warn"
    message: str
    # Deal context for the LLM explainer.
    stage: str = ""
    industry: str = ""
    status: str = ""


@dataclass
class ReconciliationResult:
    all_clear: bool
    flags: list[ReconciliationFlag]
    checked: int
    skipped: list[str]              # deals with no provided IRR/MOIC to compare
    residual_convention: str = "year_end"
    extra: dict = field(default_factory=dict)

    def summary(self) -> str:
        if self.all_clear:
            return f"All checks passed — {self.checked} deal(s) reconciled cleanly."
        warns = sum(1 for f in self.flags if f.severity == "warn")
        infos = sum(1 for f in self.flags if f.severity == "info")
        lines = [
            f"{len(self.flags)} reconciliation flag(s): {warns} to review, {infos} expected."
        ]
        for f in self.flags:
            lines.append(f"  [{f.deal}] {f.message}")
        return "\n".join(lines)

    def to_dicts(self) -> list[dict]:
        """Stable, serializable flag list — the contract for the LLM explainer."""
        return [asdict(f) for f in self.flags]


def reconcile(result: CalculationResult) -> ReconciliationResult:
    """Run all reconciliation checks. Never raises, never blocks."""
    flags: list[ReconciliationFlag] = []
    skipped: list[str] = []
    convention = result.residual_convention
    checked = 0

    for d in result.portfolio.deal_metrics:
        is_unrealized = "exit" not in (d.status or "").lower() and d.residual_value > 0
        compared = False

        # IRR
        if d.irr_provided is not None and d.irr_computed is not None:
            compared = True
            gap = d.irr_computed - d.irr_provided
            if abs(gap) > IRR_TOLERANCE:
                expected = convention == "year_end" and is_unrealized
                flags.append(ReconciliationFlag(
                    deal=d.spv_code or d.company,
                    check="irr",
                    our_value=d.irr_computed,
                    provided_value=d.irr_provided,
                    gap=gap,
                    gap_pct=gap,
                    severity="info" if expected else "warn",
                    message=(
                        f"IRR: ours {d.irr_computed:.1%} vs sheet {d.irr_provided:.1%} "
                        f"(gap {gap:+.1%})."
                        + (" Expected under year-end residual dating; switch the residual"
                           " convention to 'as_of' to reconcile." if expected else "")
                    ),
                    stage=d.stage, industry=d.industry, status=d.status,
                ))

        # MOIC
        if d.moic_provided is not None:
            compared = True
            gap = d.moic_computed - d.moic_provided
            if abs(gap) > MOIC_TOLERANCE:
                flags.append(ReconciliationFlag(
                    deal=d.spv_code or d.company,
                    check="moic",
                    our_value=d.moic_computed,
                    provided_value=d.moic_provided,
                    gap=gap,
                    gap_pct=None,
                    severity="warn",
                    message=(
                        f"MOIC: ours {d.moic_computed:.2f}x vs sheet {d.moic_provided:.2f}x "
                        f"(gap {gap:+.2f}x). Check invested, residual, or distributions."
                    ),
                    stage=d.stage, industry=d.industry, status=d.status,
                ))

        # Commitment sum
        commitment_total = result.deal_commitment_totals.get(d.company, 0.0)
        gap = commitment_total - d.total_invested
        if abs(gap) > COMMITMENT_TOLERANCE:
            flags.append(ReconciliationFlag(
                deal=d.spv_code or d.company,
                check="commitment_sum",
                our_value=commitment_total,
                provided_value=d.total_invested,
                gap=gap,
                gap_pct=None,
                severity="warn",
                message=(
                    f"Commitments total ${commitment_total:,.0f} but the deal's total "
                    f"invested is ${d.total_invested:,.0f} (gap ${gap:+,.0f})."
                ),
                stage=d.stage, industry=d.industry, status=d.status,
            ))

        if compared:
            checked += 1
        else:
            skipped.append(d.spv_code or d.company)

    return ReconciliationResult(
        all_clear=len(flags) == 0,
        flags=flags,
        checked=checked,
        skipped=skipped,
        residual_convention=convention,
    )
