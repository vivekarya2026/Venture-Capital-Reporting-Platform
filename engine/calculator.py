"""
Financial calculations: true XIRR from dated cash flows, straight proration,
MOIC, DPI, and allocation by industry and stage.

Methodology (per the K Street PRD):
  - An investor's share of a company is commitment / company.total_invested.
    Their share of the company's current value and cash flows follows from that
    proportion. There is no management-fee or carry netting; the deal fee is a
    disclosed figure, not deducted from investor numbers.
  - IRR is recomputed from the company's yearly cash-flow row (which already
    carries the signed investment outflow and any realized distributions), with
    the residual value dated per the residual-value convention.
  - MOIC = (current value + distributions) / invested.

Residual-value convention (PRD US-010): how unrealized residual value is dated
in IRR. 'year_end' (default) adds it to the final year's cash flow and uses an
equal-annual IRR. 'as_of' dates it to an explicit valuation date (a fractional
final period), which reproduces the source sheet's IRR for unrealized deals.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy_financial as npf

from .workbook import DealRow, InvestorCommitmentRow, WorkbookData

DEFAULT_RESIDUAL_CONVENTION = "year_end"

# Known industry-label variants collapsed so charts don't split one industry.
_INDUSTRY_ALIASES = {
    "consumer products": "Consumer",
    "consumer product": "Consumer",
    "fin tech": "Fintech",
    "climate tech": "Climatetech",
}


# ---------------------------------------------------------------------------
# Output types
# ---------------------------------------------------------------------------

@dataclass
class AllocationSlice:
    label: str
    amount: float
    pct: float          # 0..1 of the total
    count: int


@dataclass
class TimelinePoint:
    """One year on the cumulative net-cash-flow curve (the J-curve)."""
    year: int
    net: float          # signed net cash flow that year (negative = invested)
    cumulative: float   # running sum through that year (residual folded into the last year)


@dataclass
class DealMetrics:
    company: str
    investment_name: str
    stage: str
    spv_code: str
    industry: str
    status: str
    total_invested: float
    residual_value: float
    distributions: float
    irr_computed: float | None
    moic_computed: float
    dpi: float
    irr_provided: float | None
    moic_provided: float | None
    cashflows: list[tuple[int, float]] = field(default_factory=list)


@dataclass
class InvestorDealPosition:
    company: str
    stage: str
    industry: str
    commitment: float       # gross amount committed (= paid in; no fee netting)
    share: float            # commitment / company total invested
    current_value: float    # prorated share of residual value
    distributions: float    # prorated share of realized distributions
    deal_fee: float         # disclosed, not netted
    moic: float


@dataclass
class InvestorMetrics:
    investor_name: str
    email: str | None
    entity_type: str
    status: str
    is_active: bool
    total_paid_in: float
    total_current_value: float
    total_distributions: float
    portfolio_irr: float | None
    portfolio_moic: float
    positions: list[InvestorDealPosition] = field(default_factory=list)
    allocation_by_industry: list[AllocationSlice] = field(default_factory=list)
    allocation_by_stage: list[AllocationSlice] = field(default_factory=list)
    cashflow_timeline: list[TimelinePoint] = field(default_factory=list)


@dataclass
class PortfolioMetrics:
    total_invested: float
    total_current_value: float
    total_distributions: float
    gross_irr: float | None
    gross_moic: float
    dpi: float
    deal_metrics: list[DealMetrics] = field(default_factory=list)
    allocation_by_industry: list[AllocationSlice] = field(default_factory=list)
    allocation_by_stage: list[AllocationSlice] = field(default_factory=list)
    cashflow_timeline: list[TimelinePoint] = field(default_factory=list)


@dataclass
class CalculationResult:
    investors: list[InvestorMetrics]
    portfolio: PortfolioMetrics
    deal_commitment_totals: dict[str, float]
    residual_convention: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute(
    data: WorkbookData,
    *,
    residual_convention: str = DEFAULT_RESIDUAL_CONVENTION,
    as_of_date: date | None = None,
) -> CalculationResult:
    """Run all financial calculations from parsed workbook data."""
    deal_map = {d.company: d for d in data.deals}
    commitment_totals = _sum_commitments_by_deal(data.commitments)
    deal_metrics = [_deal_metrics(d, residual_convention, as_of_date) for d in data.deals]

    investors = _investor_metrics(
        data.commitments, deal_map, residual_convention, as_of_date
    )
    portfolio = _portfolio_metrics(deal_metrics, residual_convention, as_of_date)

    return CalculationResult(
        investors=investors,
        portfolio=portfolio,
        deal_commitment_totals=commitment_totals,
        residual_convention=residual_convention,
    )


# ---------------------------------------------------------------------------
# Deal-level
# ---------------------------------------------------------------------------

def _deal_metrics(deal: DealRow, convention: str, as_of_date: date | None) -> DealMetrics:
    invested = deal.total_invested
    residual = deal.residual_value
    yearly = [(c.year, c.amount) for c in deal.cashflows]
    distributions = sum(a for _, a in yearly if a > 0)

    moic = (residual + distributions) / invested if invested else 0.0
    dpi = distributions / invested if invested else 0.0
    irr = _company_xirr(yearly, residual, convention, as_of_date)

    return DealMetrics(
        company=deal.company,
        investment_name=deal.investment_name,
        stage=deal.stage,
        spv_code=deal.spv_code,
        industry=_norm_industry(deal.industry),
        status=deal.company_status,
        total_invested=invested,
        residual_value=residual,
        distributions=distributions,
        irr_computed=irr,
        moic_computed=moic,
        dpi=dpi,
        irr_provided=deal.irr_provided,
        moic_provided=deal.moic_provided,
        cashflows=yearly,
    )


# ---------------------------------------------------------------------------
# Investor-level
# ---------------------------------------------------------------------------

def _build_timeline(merged: dict[int, float], residual: float) -> list[TimelinePoint]:
    """Cumulative net-cash-flow curve from summed yearly flows.

    Additive/illustrative only — does not feed any IRR/MOIC. The unrealized
    residual is folded into the final year (mirrors the year_end convention), so
    the final cumulative equals current value + distributions − paid in.
    """
    if not merged:
        return []
    years = sorted(merged)
    flows = dict(merged)  # copy: never mutate the caller's IRR input
    if residual:
        flows[years[-1]] = flows[years[-1]] + residual
    points: list[TimelinePoint] = []
    cum = 0.0
    for y in years:
        cum += flows[y]
        points.append(TimelinePoint(year=y, net=flows[y], cumulative=cum))
    return points


def _sum_commitments_by_deal(rows: list[InvestorCommitmentRow]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in rows:
        totals[row.company] = totals.get(row.company, 0.0) + row.commitment
    return totals


def _investor_metrics(
    rows: list[InvestorCommitmentRow],
    deal_map: dict[str, DealRow],
    convention: str,
    as_of_date: date | None,
) -> list[InvestorMetrics]:
    by_investor: dict[str, list[InvestorCommitmentRow]] = {}
    for row in rows:
        by_investor.setdefault(row.investor_name, []).append(row)

    results: list[InvestorMetrics] = []
    for name, commitments in by_investor.items():
        first = commitments[0]
        positions: list[InvestorDealPosition] = []
        # Merge prorated yearly cash flows across this investor's positions.
        merged: dict[int, float] = {}
        merged_residual = 0.0

        for c in commitments:
            deal = deal_map.get(c.company)
            if deal is None:
                continue
            denom = deal.total_invested
            share = c.commitment / denom if denom else 0.0

            current_value = share * deal.residual_value
            dist = share * sum(cf.amount for cf in deal.cashflows if cf.amount > 0)
            paid_in = c.commitment
            moic = (current_value + dist) / paid_in if paid_in else 0.0

            positions.append(InvestorDealPosition(
                company=c.company,
                stage=deal.stage,
                industry=_norm_industry(deal.industry),
                commitment=c.commitment,
                share=share,
                current_value=current_value,
                distributions=dist,
                deal_fee=c.deal_fee,
                moic=moic,
            ))

            for cf in deal.cashflows:
                merged[cf.year] = merged.get(cf.year, 0.0) + share * cf.amount
            merged_residual += share * deal.residual_value

        total_paid_in = sum(p.commitment for p in positions)
        total_value = sum(p.current_value for p in positions)
        total_dist = sum(p.distributions for p in positions)
        net_moic = (total_value + total_dist) / total_paid_in if total_paid_in else 0.0

        yearly = sorted(merged.items())
        portfolio_irr = _company_xirr(yearly, merged_residual, convention, as_of_date)

        results.append(InvestorMetrics(
            investor_name=name,
            email=first.email,
            entity_type=first.entity_type,
            status=first.status,
            is_active=any(c.is_active for c in commitments),
            total_paid_in=total_paid_in,
            total_current_value=total_value,
            total_distributions=total_dist,
            portfolio_irr=portfolio_irr,
            portfolio_moic=net_moic,
            positions=positions,
            allocation_by_industry=_allocate((p.industry, p.current_value) for p in positions),
            allocation_by_stage=_allocate((p.stage, p.current_value) for p in positions),
            cashflow_timeline=_build_timeline(merged, merged_residual),
        ))

    return results


# ---------------------------------------------------------------------------
# Portfolio-level
# ---------------------------------------------------------------------------

def _portfolio_metrics(
    deal_metrics: list[DealMetrics], convention: str, as_of_date: date | None
) -> PortfolioMetrics:
    total_invested = sum(d.total_invested for d in deal_metrics)
    total_value = sum(d.residual_value for d in deal_metrics)
    total_dist = sum(d.distributions for d in deal_metrics)

    gross_moic = (total_value + total_dist) / total_invested if total_invested else 0.0
    dpi = total_dist / total_invested if total_invested else 0.0

    # Portfolio XIRR from the summed yearly cash flows across all deals.
    merged: dict[int, float] = {}
    merged_residual = 0.0
    for d in deal_metrics:
        for year, amount in d.cashflows:
            merged[year] = merged.get(year, 0.0) + amount
        merged_residual += d.residual_value
    gross_irr = _company_xirr(sorted(merged.items()), merged_residual, convention, as_of_date)

    return PortfolioMetrics(
        total_invested=total_invested,
        total_current_value=total_value,
        total_distributions=total_dist,
        gross_irr=gross_irr,
        gross_moic=gross_moic,
        dpi=dpi,
        deal_metrics=deal_metrics,
        allocation_by_industry=_allocate((d.industry, d.residual_value) for d in deal_metrics),
        allocation_by_stage=_allocate((d.stage, d.residual_value) for d in deal_metrics),
        cashflow_timeline=_build_timeline(merged, merged_residual),
    )


# ---------------------------------------------------------------------------
# Allocation
# ---------------------------------------------------------------------------

def _norm_industry(label: str) -> str:
    s = (label or "").strip()
    if not s:
        return "Unspecified"
    return _INDUSTRY_ALIASES.get(s.lower(), s)


def _allocate(items) -> list[AllocationSlice]:
    """Group (label, weight) pairs into allocation slices, sorted by weight desc."""
    buckets: dict[str, list[float]] = {}
    for label, weight in items:
        label = (label or "Unspecified").strip() or "Unspecified"
        b = buckets.setdefault(label, [0.0, 0])
        b[0] += float(weight)
        b[1] += 1
    total = sum(v[0] for v in buckets.values())
    slices = [
        AllocationSlice(label=k, amount=v[0], pct=(v[0] / total if total else 0.0), count=int(v[1]))
        for k, v in buckets.items()
    ]
    slices.sort(key=lambda s: s.amount, reverse=True)
    return slices


# ---------------------------------------------------------------------------
# XIRR
# ---------------------------------------------------------------------------

def _company_xirr(
    yearly: list[tuple[int, float]],
    residual: float,
    convention: str,
    as_of_date: date | None,
) -> float | None:
    """Compute XIRR for a yearly cash-flow series plus a residual value, dated per
    the residual-value convention. Returns None if it cannot be solved."""
    if not yearly:
        return None
    years = [y for y, _ in yearly]
    amounts = [a for _, a in yearly]

    if convention == "as_of":
        last_year = max(years)
        valuation = as_of_date or date(last_year, 12, 31)
        # Zero-amount years contribute nothing and only distort the day-count
        # origin, so drop them before dating.
        flows: list[tuple[date, float]] = [(date(y, 12, 31), a) for y, a in yearly if a]
        if residual:
            flows.append((valuation, residual))
        flows.sort(key=lambda f: f[0])
        return _xirr_dated(flows)

    # year_end (default): equal-annual; residual lands in the final year slot.
    vector = list(amounts)
    if residual:
        vector[-1] += residual
    return _xirr_annual(vector)


def _xirr_annual(vector: list[float]) -> float | None:
    """Equal-period IRR via numpy-financial, with leading zeros trimmed."""
    i = 0
    while i < len(vector) and vector[i] == 0.0:
        i += 1
    trimmed = vector[i:]
    if len(trimmed) < 2:
        return None
    if not (any(v < 0 for v in trimmed) and any(v > 0 for v in trimmed)):
        return None
    try:
        r = npf.irr(trimmed)
    except Exception:
        return None
    if r is None or r != r:  # NaN guard
        return None
    return float(r)


def _xirr_dated(flows: list[tuple[date, float]]) -> float | None:
    """Dated IRR (Actual/365) via bisection. Returns None if not solvable."""
    flows = [(d, a) for d, a in flows if a]  # zero flows distort the origin
    if len(flows) < 2:
        return None
    if not (any(a < 0 for _, a in flows) and any(a > 0 for _, a in flows)):
        return None
    t0 = min(d for d, _ in flows)

    def xnpv(rate: float) -> float:
        return sum(a / (1.0 + rate) ** ((d - t0).days / 365.0) for d, a in flows)

    lo, hi = -0.9999, 100.0
    flo, fhi = xnpv(lo), xnpv(hi)
    if flo * fhi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        fmid = xnpv(mid)
        if abs(fmid) < 1e-7:
            return float(mid)
        if flo * fmid < 0:
            hi, fhi = mid, fmid
        else:
            lo, flo = mid, fmid
    return float((lo + hi) / 2)


def _safe_irr(cash_flows: list[float]) -> float:
    """Back-compat shim: equal-period IRR, 0.0 when unsolvable."""
    r = _xirr_annual(cash_flows)
    return 0.0 if r is None else r
