"""
PDF renderer: Jinja2 HTML templates → WeasyPrint → .pdf files.

Produces an investor statement per investor and one syndicate report. Allocation
charts are rendered server-side (matplotlib) and embedded as data-URIs, always
alongside a data-table fallback. Optional LLM narratives are injected when
supplied; the renderer itself never calls an LLM (it only renders text handed to
it), preserving the engine's no-network guarantee.

Output filenames:
  {output_dir}/{quarter}/investor_{slug}.pdf
  {output_dir}/{quarter}/syndicate_report.pdf
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from . import charts
from .calculator import AllocationSlice, InvestorMetrics, PortfolioMetrics

TEMPLATES_DIR = Path(__file__).parent / "templates"

# Brand palette + tokens are owned by engine/brand.py; fall back gracefully if
# it is not present yet (charts then use a neutral ramp).
try:  # pragma: no cover - exercised once brand.py lands
    from .brand import BRAND, CHART_PALETTE
except Exception:  # pragma: no cover
    BRAND, CHART_PALETTE = {}, None


@dataclass
class RendererResult:
    investor_pdfs: list[Path] = field(default_factory=list)
    syndicate_pdf: Path | None = None
    failed_investors: list[tuple[str, str]] = field(default_factory=list)  # (name, error)
    # Per-investor mapping {name, email, pdf_path} for persisting artifacts.
    investor_index: list[dict] = field(default_factory=list)


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    _register_filters(env)
    return env


def quarter_dir_for(output_dir: Path, quarter_label: str) -> Path:
    d = output_dir / _safe_filename(quarter_label)
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_investor_pdf(
    investor: InvestorMetrics, output_dir: Path, quarter_label: str,
    *, narrative=None, narrative_ai_skipped: bool = False,
    residual_convention: str = "year_end", env: Environment | None = None,
) -> Path:
    """Render one investor statement. Public so a batch can render incrementally."""
    return _render_investor(
        env or make_env(), investor, quarter_dir_for(output_dir, quarter_label),
        quarter_label, narrative, residual_convention, narrative_ai_skipped,
    )


def render_syndicate_pdf(
    portfolio: PortfolioMetrics, output_dir: Path, quarter_label: str,
    *, narrative=None, narrative_ai_skipped: bool = False,
    residual_convention: str = "year_end", env: Environment | None = None,
) -> Path:
    return _render_syndicate(
        env or make_env(), portfolio, quarter_dir_for(output_dir, quarter_label),
        quarter_label, narrative, residual_convention, narrative_ai_skipped,
    )


def render_all(
    investors: list[InvestorMetrics],
    portfolio: PortfolioMetrics,
    output_dir: Path,
    quarter_label: str,
    *,
    investor_narratives: dict | None = None,
    syndicate_narrative: dict | None = None,
    residual_convention: str = "year_end",
) -> RendererResult:
    """Render PDFs for all investors and the syndicate report. A per-investor
    failure is logged and the rest still render."""
    quarter_dir = quarter_dir_for(output_dir, quarter_label)
    env = make_env()
    narratives = investor_narratives or {}
    result = RendererResult()

    for investor in investors:
        try:
            narrative = narratives.get(investor.investor_name) or narratives.get(investor.email)
            pdf_path = _render_investor(
                env, investor, quarter_dir, quarter_label, narrative, residual_convention
            )
            result.investor_pdfs.append(pdf_path)
            result.investor_index.append({
                "name": investor.investor_name,
                "email": investor.email,
                "pdf_path": str(pdf_path),
            })
        except Exception as exc:
            result.failed_investors.append((investor.investor_name, str(exc)))

    try:
        result.syndicate_pdf = _render_syndicate(
            env, portfolio, quarter_dir, quarter_label, syndicate_narrative, residual_convention
        )
    except Exception as exc:
        result.failed_investors.append(("SYNDICATE_REPORT", str(exc)))

    return result


def _uri(png: bytes) -> str:
    return charts.chart_data_uri(png)


def _ratios(paid_in: float, distributions: float, current_value: float) -> dict:
    """Precompute the bridge multiples so templates do no math."""
    total = distributions + current_value
    return {
        "tvpi": (total / paid_in) if paid_in else 0.0,
        "dpi": (distributions / paid_in) if paid_in else 0.0,
        "rvpi": (current_value / paid_in) if paid_in else 0.0,
        "total_value": total,
    }


def _common_charts(industry: list[AllocationSlice], stage: list[AllocationSlice]) -> dict:
    """Allocation bars (both reports) + data-table fallbacks for accessibility."""
    return {
        "industry_chart_uri": _uri(charts.render_allocation_chart(industry, title="By industry", palette=CHART_PALETTE)),
        "stage_chart_uri": _uri(charts.render_allocation_chart(stage, title="By stage", palette=CHART_PALETTE)),
        "industry_table": charts.allocation_table(industry),
        "stage_table": charts.allocation_table(stage),
    }


def _investor_charts(inv: InvestorMetrics) -> dict:
    """Per-investor storytelling charts (kept light: bridge, J-curve, top holdings)."""
    holdings = [{"label": p.company, "value": p.current_value, "moic": p.moic} for p in inv.positions]
    points = [(t.year, t.cumulative) for t in inv.cashflow_timeline]
    ctx = {
        **_common_charts(inv.allocation_by_industry, inv.allocation_by_stage),
        # Titles are dropped: each chart sits under its own <h2>, so a baked-in
        # matplotlib title would just duplicate it (noise). Allocation sub-charts
        # keep their small titles since they share one section heading.
        "bridge_chart_uri": _uri(charts.render_value_bridge(
            paid_in=inv.total_paid_in, distributions=inv.total_distributions,
            current_value=inv.total_current_value, title="")),
        "jcurve_chart_uri": _uri(charts.render_jcurve(points, title="")),
        "top_holdings_chart_uri": _uri(charts.render_top_holdings(holdings, top_n=8, title="")),
    }
    ctx.update(_ratios(inv.total_paid_in, inv.total_distributions, inv.total_current_value))
    return ctx


def _syndicate_charts(portfolio: PortfolioMetrics) -> dict:
    """Fund-level storytelling charts incl. the heavier ones (rendered once)."""
    dm = portfolio.deal_metrics
    holdings = [{"label": d.company, "value": d.residual_value, "moic": d.moic_computed} for d in dm]
    moics = [{"label": d.company, "moic": d.moic_computed} for d in dm if d.moic_computed is not None]
    points = [(t.year, t.cumulative) for t in portfolio.cashflow_timeline]

    # Realized distributions by year (positive cash flows summed across deals).
    by_year: dict[int, float] = {}
    for d in dm:
        for year, amount in d.cashflows:
            if amount > 0:
                by_year[year] = by_year.get(year, 0.0) + amount

    # Industry × stage current-value matrix for the concentration heatmap.
    inds = sorted({d.industry for d in dm})
    stgs = sorted({d.stage for d in dm})
    matrix = [[sum(d.residual_value for d in dm if d.industry == i and d.stage == s) for s in stgs] for i in inds]

    ctx = {
        **_common_charts(portfolio.allocation_by_industry, portfolio.allocation_by_stage),
        # Titles dropped — the section <h2> labels each full-width chart (no dupes).
        "bridge_chart_uri": _uri(charts.render_value_bridge(
            paid_in=portfolio.total_invested, distributions=portfolio.total_distributions,
            current_value=portfolio.total_current_value, title="")),
        "jcurve_chart_uri": _uri(charts.render_jcurve(points, title="")),
        "top_holdings_chart_uri": _uri(charts.render_top_holdings(holdings, top_n=8, title="")),
        "moic_chart_uri": _uri(charts.render_moic_lollipop(moics, title="")),
        "exit_chart_uri": _uri(charts.render_exit_timeline(
            sorted(by_year.items()), unrealized=portfolio.total_current_value, title="")),
        "heatmap_chart_uri": _uri(charts.render_concentration_heatmap(
            matrix, inds, stgs, title="")),
    }
    ctx.update(_ratios(portfolio.total_invested, portfolio.total_distributions, portfolio.total_current_value))
    return ctx


def _render_investor(env, investor, output_dir, quarter_label, narrative, residual_convention,
                     narrative_ai_skipped=False) -> Path:
    template = env.get_template("investor_statement.html")
    html_content = template.render(
        investor=investor,
        quarter=quarter_label,
        narrative=narrative,
        narrative_ai_skipped=narrative_ai_skipped,
        residual_convention=residual_convention,
        brand=BRAND,
        **_investor_charts(investor),
    )
    slug = _safe_filename(investor.investor_name)
    out_path = output_dir / f"investor_{slug}.pdf"
    HTML(string=html_content, base_url=str(TEMPLATES_DIR)).write_pdf(str(out_path))
    return out_path


def _render_syndicate(env, portfolio, output_dir, quarter_label, narrative, residual_convention,
                      narrative_ai_skipped=False) -> Path:
    template = env.get_template("syndicate_report.html")
    html_content = template.render(
        portfolio=portfolio,
        quarter=quarter_label,
        narrative=narrative,
        narrative_ai_skipped=narrative_ai_skipped,
        residual_convention=residual_convention,
        brand=BRAND,
        **_syndicate_charts(portfolio),
    )
    out_path = output_dir / "syndicate_report.pdf"
    HTML(string=html_content, base_url=str(TEMPLATES_DIR)).write_pdf(str(out_path))
    return out_path


def _safe_filename(name: str) -> str:
    return re.sub(r"[^a-z0-9_-]", "_", name.lower()).strip("_")


def _register_filters(env: Environment) -> None:
    env.filters["currency"] = lambda v: f"${v:,.0f}" if v is not None else "n/a"
    env.filters["pct"] = lambda v: f"{v:.1%}" if v is not None else "n/a"
    env.filters["moic"] = lambda v: f"{v:.2f}x" if v is not None else "n/a"
