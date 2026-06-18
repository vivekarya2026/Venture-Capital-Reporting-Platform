"""
Allocation chart rendering: real image bytes, data-URI, table fallback, palette
override, and graceful single-slice / empty handling.
"""
from engine import charts
from engine.calculator import AllocationSlice


def _slices(n: int) -> list[AllocationSlice]:
    return [AllocationSlice(label=f"Sector {i}", amount=100 - i, pct=(100 - i) / 1000, count=1)
            for i in range(n)]


def test_renders_png_bytes():
    png = charts.render_allocation_chart(_slices(4), title="By Industry")
    assert isinstance(png, bytes) and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_data_uri_prefix():
    png = charts.render_allocation_chart(_slices(3))
    uri = charts.chart_data_uri(png)
    assert uri.startswith("data:image/png;base64,")


def test_single_slice_does_not_raise():
    png = charts.render_allocation_chart(_slices(1))
    assert png and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_empty_renders_placeholder():
    png = charts.render_allocation_chart([])
    assert png and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_many_slices_use_bar_chart():
    # >8 slices switches to bars; should still render.
    png = charts.render_allocation_chart(_slices(12))
    assert png and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_palette_override_accepted():
    png = charts.render_allocation_chart(_slices(3), palette=["#84CC16", "#27272A", "#A1A1AA"])
    assert png and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_allocation_table_matches_slices():
    slices = _slices(3)
    table = charts.allocation_table(slices)
    assert [r["label"] for r in table] == [s.label for s in slices]
    assert table[0]["amount"] == slices[0].amount
    assert set(table[0]) == {"label", "amount", "pct", "count"}
