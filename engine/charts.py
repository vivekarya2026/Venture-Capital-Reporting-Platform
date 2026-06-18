"""
Server-side report charts (matplotlib, headless).

Renders the storytelling visuals — allocation bars, a TVPI value bridge, a
J-curve (cumulative cash flow), ranked top holdings, a per-deal MOIC lollipop, a
realized/unrealized timeline, and an industry×stage concentration heatmap — to
PNGs returned as base64 data-URIs for inline embedding in WeasyPrint HTML.

Every chart degrades to a clean placeholder on empty/insufficient data (a chart
bug never blocks the report), and the allocation breakdown always also exposes a
data-table fallback so the numbers survive without the image (accessibility).
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: no display, safe under a server / WeasyPrint

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as _fm  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

from .calculator import AllocationSlice  # noqa: E402

# Register the bundled Inter TTFs so chart type matches the web app + the PDF body
# (DejaVu Sans stays as matplotlib's always-present fallback, so text never breaks).
_FONT_DIR = Path(__file__).parent / "assets" / "fonts"
for _f in ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf"):
    try:
        _fm.fontManager.addfont(str(_FONT_DIR / _f))
    except Exception:  # missing font never blocks a render
        pass
matplotlib.rcParams["font.family"] = ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"]
matplotlib.rcParams["svg.fonttype"] = "none"

# Brand-mirrored colors (see engine/brand.py). Kept local so charts.py renders
# standalone; the renderer can still pass an explicit `palette` to allocation bars.
_INK = "#27272A"
_MUTED = "#52525B"
_FAINT = "#71717A"
_NEUTRAL_RAMP = ["#3F3F46", "#52525B", "#71717A", "#A1A1AA", "#D4D4D8", "#E4E4E7"]
CHART_PALETTE = ["#65A30D", "#84CC16", "#4D7C0F", "#A3E635", "#3F6212", "#BEF264", "#1A2E05", "#D9F99D"]
CHART_BASELINE = "#A1A1AA"
CHART_POS = "#65A30D"
CHART_NEG = "#B91C1C"
CHART_DIST = "#4D7C0F"   # realized distributions (DPI)
CHART_VALUE = "#84CC16"  # current value (RVPI)
CHART_HEATMAP_HI = "#84CC16"


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def allocation_table(slices: list[AllocationSlice]) -> list[dict]:
    """Data-table fallback rendered alongside (or instead of) the chart image."""
    return [
        {"label": s.label, "amount": s.amount, "pct": s.pct, "count": s.count}
        for s in slices
    ]


def chart_data_uri(png_bytes: bytes, mime: str = "image/png") -> str:
    """Base64 data-URI for inline <img src> in HTML or JSON payloads."""
    return f"data:{mime};base64,{base64.b64encode(png_bytes).decode('ascii')}"


def _new_fig(w: float, h: float, dpi: int = 150):
    fig, ax = plt.subplots(figsize=(w, h), dpi=dpi)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    return fig, ax


def _save(fig, fmt: str = "png") -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, bbox_inches="tight", transparent=True, pad_inches=0.04)
    plt.close(fig)
    return buf.getvalue()


def _placeholder(ax, text: str) -> None:
    ax.text(0.5, 0.5, text, ha="center", va="center", fontsize=10, color=_FAINT,
            transform=ax.transAxes)
    ax.axis("off")


def _title(ax, title: str) -> None:
    if title:
        ax.set_title(title, fontsize=10, color=_INK, pad=8, loc="left", fontweight="bold")


def _money(x: float) -> str:
    a = abs(x)
    if a >= 1_000_000:
        return f"${x / 1_000_000:.1f}M"
    if a >= 1_000:
        return f"${x / 1_000:.0f}K"
    return f"${x:.0f}"


# ---------------------------------------------------------------------------
# Allocation bars (replaces the old donut; signature preserved for tests)
# ---------------------------------------------------------------------------

def render_allocation_chart(
    slices: list[AllocationSlice],
    *,
    title: str = "",
    palette: list[str] | None = None,
    fmt: str = "png",
) -> bytes:
    """Horizontal allocation bars (was a donut). Always text-labels each slice so
    it reads without color; empty input renders a placeholder rather than raising."""
    colors = palette or CHART_PALETTE
    nonzero = [s for s in slices if s.amount > 0]
    h = max(1.4, 0.36 * max(len(nonzero), 1) + 0.45)
    fig, ax = _new_fig(3.7, h)

    if not nonzero:
        _placeholder(ax, "No allocation data")
    else:
        y = range(len(nonzero))
        ax.barh(list(y), [s.amount for s in nonzero],
                color=[colors[i % len(colors)] for i in range(len(nonzero))], height=0.66)
        ax.set_yticks(list(y))
        ax.set_yticklabels([s.label for s in nonzero], fontsize=8, color=_INK)
        ax.invert_yaxis()
        maxv = max(s.amount for s in nonzero)
        for i, s in enumerate(nonzero):
            ax.text(s.amount + maxv * 0.02, i, f"{s.pct:.0%}", va="center", fontsize=7.5, color=_MUTED)
        ax.set_xlim(0, maxv * 1.16)
        ax.spines["left"].set_visible(False)
        ax.tick_params(left=False, bottom=False, labelbottom=False)

    _title(ax, title)
    return _save(fig, fmt)


# ---------------------------------------------------------------------------
# TVPI value bridge
# ---------------------------------------------------------------------------

def render_value_bridge(*, paid_in: float, distributions: float, current_value: float,
                        title: str = "") -> bytes:
    """Paid-in vs (Distributions=DPI) + (Current value=RVPI) = Total value (TVPI)."""
    fig, ax = _new_fig(7.4, 1.75)
    total = distributions + current_value
    tvpi = total / paid_in if paid_in else 0.0
    span = max(paid_in, total) or 1.0

    ax.barh(1, paid_in, color=_MUTED, height=0.52)
    ax.barh(0, distributions, color=CHART_DIST, height=0.52)
    ax.barh(0, current_value, left=distributions, color=CHART_VALUE, height=0.52)
    ax.axvline(paid_in, color=CHART_BASELINE, lw=1, ls=(0, (4, 3)))

    ax.text(paid_in + span * 0.01, 1, f"Paid in {_money(paid_in)}", va="center", ha="left",
            fontsize=8, color=_INK)
    if distributions > span * 0.06:
        ax.text(distributions / 2, 0, _money(distributions), va="center", ha="center",
                fontsize=7.5, color="#FFFFFF")
    if current_value > span * 0.06:
        ax.text(distributions + current_value / 2, 0, _money(current_value), va="center",
                ha="center", fontsize=7.5, color="#1A2E05")
    ax.text(total + span * 0.01, 0, f"{tvpi:.2f}x TVPI · {_money(total)}", va="center",
            ha="left", fontsize=9, color=_INK, fontweight="bold")

    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Total value", "Paid in"], fontsize=8, color=_MUTED)
    ax.set_xlim(0, span * 1.30)
    ax.set_ylim(-0.6, 1.6)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelbottom=False)
    _title(ax, title)
    return _save(fig)


# ---------------------------------------------------------------------------
# J-curve (cumulative net cash flow)
# ---------------------------------------------------------------------------

def render_jcurve(points: list[tuple[int, float]], *, title: str = "") -> bytes:
    """`points` = [(year, cumulative_net)]. Line + area crossing the zero baseline."""
    fig, ax = _new_fig(7.4, 2.4)
    pts = [(int(y), float(c)) for y, c in points]
    if len(pts) < 2:
        _placeholder(ax, "Insufficient cash-flow history")
        _title(ax, title)
        return _save(fig)

    years = [y for y, _ in pts]
    cum = [c for _, c in pts]
    ax.axhline(0, color=CHART_BASELINE, lw=1)
    ax.fill_between(years, cum, 0, where=[c >= 0 for c in cum], color=CHART_VALUE,
                    alpha=0.25, interpolate=True)
    ax.fill_between(years, cum, 0, where=[c < 0 for c in cum], color=CHART_NEG,
                    alpha=0.16, interpolate=True)
    ax.plot(years, cum, color="#3F6212", lw=2, zorder=3)
    ax.scatter(years, cum, s=14, color="#3F6212", zorder=4)
    ax.annotate(_money(cum[-1]), xy=(years[-1], cum[-1]), xytext=(0, 7),
                textcoords="offset points", fontsize=8.5, color=_INK,
                ha="right", fontweight="bold")

    step = max(1, len(years) // 8)
    ax.set_xticks(years[::step])
    ax.tick_params(labelsize=7, colors=_FAINT)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: _money(v)))
    ax.spines["left"].set_visible(False)
    ax.margins(x=0.02)
    _title(ax, title)
    return _save(fig)


# ---------------------------------------------------------------------------
# Ranked top holdings
# ---------------------------------------------------------------------------

def render_top_holdings(rows: list[dict], *, top_n: int = 8, title: str = "") -> bytes:
    """`rows` = [{label, value, moic}]. Ranked horizontal bars labeled $ + MOIC."""
    fig, ax = _new_fig(7.4, 0.0)  # height set after we know N
    ranked = sorted([r for r in rows if r.get("value", 0) > 0],
                    key=lambda r: r["value"], reverse=True)[:top_n]
    if not ranked:
        _placeholder(ax, "No holdings")
        _title(ax, title)
        return _save(fig)

    fig.set_size_inches(7.4, 0.34 * len(ranked) + 0.5)
    y = range(len(ranked))
    maxv = max(r["value"] for r in ranked)
    ax.barh(list(y), [r["value"] for r in ranked], color=CHART_POS, height=0.62)
    ax.set_yticks(list(y))
    ax.set_yticklabels([r["label"] for r in ranked], fontsize=8, color=_INK)
    ax.invert_yaxis()
    for i, r in enumerate(ranked):
        ax.text(r["value"] + maxv * 0.02, i, f"{_money(r['value'])}  ·  {r.get('moic', 0):.2f}x",
                va="center", fontsize=7.5, color=_MUTED)
    ax.set_xlim(0, maxv * 1.30)
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelbottom=False)
    _title(ax, title)
    return _save(fig)


# ---------------------------------------------------------------------------
# Per-deal MOIC lollipop
# ---------------------------------------------------------------------------

def render_moic_lollipop(rows: list[dict], *, baseline: float = 1.0, title: str = "") -> bytes:
    """`rows` = [{label, moic}]. Stem from break-even (1.0x) to a dot at MOIC."""
    fig, ax = _new_fig(7.4, 0.0)
    ranked = sorted([r for r in rows if r.get("moic") is not None],
                    key=lambda r: r["moic"], reverse=True)
    if not ranked:
        _placeholder(ax, "No MOIC data")
        _title(ax, title)
        return _save(fig)

    fig.set_size_inches(7.4, 0.26 * len(ranked) + 0.5)
    y = range(len(ranked))
    moics = [r["moic"] for r in ranked]
    colors = [CHART_POS if m >= baseline else CHART_NEG for m in moics]
    ax.hlines(list(y), baseline, moics, color=colors, lw=1.6, alpha=0.7)
    ax.scatter(moics, list(y), color=colors, s=36, zorder=3)
    ax.axvline(baseline, color=CHART_BASELINE, lw=1, ls=(0, (4, 3)))
    ax.set_yticks(list(y))
    ax.set_yticklabels([r["label"] for r in ranked], fontsize=8, color=_INK)
    ax.invert_yaxis()
    # Label each dot with a fixed 9pt screen-space gap so the leading digit never
    # hides behind the dot, regardless of how the outlier stretches the x-axis.
    for i, m in enumerate(moics):
        ax.annotate(f"{m:.2f}x", xy=(m, i), xytext=(9, 0), textcoords="offset points",
                    va="center", ha="left", fontsize=7.5, color=_MUTED)
    # Right padding so the widest label (e.g. "10.70x") clears the figure edge.
    ax.set_xlim(0, max(max(moics), baseline) * 1.28 + 0.1)
    # Break-even caption above the top row (was colliding with the bottom label).
    ax.text(baseline, -0.7, "1.0x break-even", fontsize=6.5, color=_FAINT, ha="center", va="bottom")
    ax.spines["left"].set_visible(False)
    ax.tick_params(left=False, labelsize=7, colors=_FAINT)
    _title(ax, title)
    return _save(fig)


# ---------------------------------------------------------------------------
# Realized vs unrealized timeline
# ---------------------------------------------------------------------------

def render_exit_timeline(realized_by_year: list[tuple[int, float]], *, unrealized: float = 0.0,
                         title: str = "") -> bytes:
    """Bars of realized distributions per year + a final unrealized (current-value) block.

    Rendered full-width: integer year ticks, value labels on each bar, and a clear
    realized/unrealized legend.
    """
    fig, ax = _new_fig(7.4, 2.1)
    realized = [(int(y), float(a)) for y, a in realized_by_year if a]
    if not realized and not unrealized:
        _placeholder(ax, "No realizations yet")
        _title(ax, title)
        return _save(fig)

    years = [y for y, _ in realized]
    vals = [a for _, a in realized]
    tops: list[tuple[float, float]] = []  # (x, top-of-bar) for value labels
    if years:
        ax.bar(years, vals, color=CHART_DIST, width=0.6, label="Realized (distributions)")
        tops += [(x, v) for x, v in zip(years, vals)]
        if unrealized:
            ax.bar([years[-1]], [unrealized], bottom=[vals[-1]], color=CHART_VALUE, width=0.6,
                   alpha=0.85, label="Unrealized (current value)")
            tops[-1] = (years[-1], vals[-1] + unrealized)
        # one tick per actual year — no fractional 2023.5 labels
        ax.set_xticks(years)
        ax.set_xticklabels([str(y) for y in years])
        ax.margins(x=0.12)
    elif unrealized:
        ax.bar([0], [unrealized], color=CHART_VALUE, width=0.6, label="Unrealized (current value)")
        tops.append((0, unrealized))
        ax.set_xticks([])

    top = max((t for _, t in tops), default=0.0)
    for x, t in tops:
        ax.text(x, t + top * 0.02, _money(t), ha="center", va="bottom", fontsize=7, color=_MUTED)
    ax.set_ylim(0, top * 1.18 or 1)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: _money(v)))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.tick_params(labelsize=7.5, colors=_FAINT)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="y", color=_NEUTRAL_RAMP[-1], lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    _title(ax, title)
    return _save(fig)


# ---------------------------------------------------------------------------
# Industry × stage concentration heatmap
# ---------------------------------------------------------------------------

def render_concentration_heatmap(matrix: list[list[float]], row_labels: list[str],
                                 col_labels: list[str], *, title: str = "") -> bytes:
    """Current-value intensity over industry (rows) × stage (cols).

    Rows whose entire current value is zero (e.g. a fully-realized industry) are
    dropped so the grid isn't mostly empty; cells are sized and labeled for a
    full-width render with thin separators so the matrix reads as a clean grid.
    """
    total = sum(sum(r) for r in matrix) if matrix else 0.0
    # Keep only industries that actually carry current value (drop empty rows).
    kept = [(lbl, row) for lbl, row in zip(row_labels, matrix) if sum(row) > 0] if matrix else []
    if not kept or not total:
        fig, ax = _new_fig(7.4, 2.0)
        _placeholder(ax, "No concentration data")
        _title(ax, title)
        return _save(fig)
    row_labels = [lbl for lbl, _ in kept]
    matrix = [row for _, row in kept]

    fig, ax = _new_fig(7.4, 0.42 * len(row_labels) + 1.0)
    cmap = LinearSegmentedColormap.from_list("ksc_lime", ["#F4F7EE", CHART_HEATMAP_HI])
    vmax = max(max(r) for r in matrix) or 1.0
    ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=0, vmax=vmax)

    # thin white separators between cells → reads as a grid, not a blob
    ax.set_xticks([x - 0.5 for x in range(1, len(col_labels))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(row_labels))], minor=True)
    ax.grid(which="minor", color="#FFFFFF", lw=2)
    ax.tick_params(which="minor", length=0)

    ax.set_xticks(range(len(col_labels)))
    ax.set_xticklabels(col_labels, fontsize=8.5, color=_INK, rotation=20, ha="right")
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=8.5, color=_INK)
    ax.tick_params(length=0)
    for sp in ("left", "bottom", "top", "right"):
        ax.spines[sp].set_visible(False)
    for i, row in enumerate(matrix):
        for j, v in enumerate(row):
            if v <= 0:
                ax.text(j, i, "·", ha="center", va="center", fontsize=8, color=_FAINT)
                continue
            pct = v / total
            txt_color = "#1A2E05" if v < vmax * 0.55 else "#FFFFFF"
            ax.text(j, i, f"{pct:.0%}", ha="center", va="center", fontsize=8.5,
                    fontweight="bold", color=txt_color)
    _title(ax, title)
    return _save(fig)
