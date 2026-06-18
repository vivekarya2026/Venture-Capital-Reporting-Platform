"""
Brand tokens for the PDF (and the matplotlib chart palette).

Mirror of web/src/styles/tokens.css. The web UI is dark/lime; investor
statements are printed/archived documents, so the PDF uses a light "paper"
ground that carries the brand through lime accents and clean sans/mono type.
Lime is an accent only (it fails WCAG as body text on white); small lime-colored
text uses the darker lime-700.

Fonts: Inter / JetBrains Mono (the same families the web app uses) are bundled as
TTFs under assets/fonts and loaded via @font-face in the PDF templates, so the PDF
matches the website exactly. matplotlib charts register the same Inter TTF so chart
and HTML type match. `fonts_base` is the file:// URI the @font-face url()s resolve
against.
"""
from __future__ import annotations

from pathlib import Path

_ASSETS = Path(__file__).parent / "assets"
_FONTS_BASE = (_ASSETS / "fonts").resolve().as_uri()  # file:///…/engine/assets/fonts


def _load_svg(name: str) -> str:
    """Inline an SVG wordmark for the PDF header; '' if missing (header degrades to text)."""
    try:
        return (_ASSETS / name).read_text(encoding="utf-8")
    except Exception:
        return ""


# Used by Jinja PDF templates as `{{ brand.* }}`.
BRAND = {
    "accent": "#84CC16",        # lime — keylines, chart fills, accents
    "accent_text": "#4D7C0F",   # lime-700 — passes 4.5:1 on white for small text
    "accent_wash": "#F0FDD4",   # lime-50 — hero / bridge background tint
    "ink": "#18181B",           # body text / headings
    "muted": "#52525B",         # secondary text (passes on white)
    "faint": "#A1A1AA",         # captions / metadata
    "paper": "#FFFFFF",
    "paper_alt": "#FAFAFA",     # zebra rows / metric tiles
    "hairline": "#E4E4E7",      # borders / dividers
    "radius": "11pt",           # ~15px at print scale
    "font_display": "'Inter', 'Helvetica Neue', Arial, sans-serif",
    "font_mono": "'JetBrains Mono', Menlo, 'SF Mono', monospace",
    "fonts_base": _FONTS_BASE,  # @font-face url() base (file:// to assets/fonts)
    "logo_svg_dark": _load_svg("wordmark-dark.svg"),
}

# Lime-family ramp for matplotlib allocation/holdings charts on the paper ground.
CHART_PALETTE = [
    "#65A30D", "#84CC16", "#4D7C0F", "#A3E635", "#3F6212", "#BEF264", "#1A2E05", "#D9F99D",
]

# Semantic chart colors for the storytelling charts (J-curve, lollipop, bridge).
CHART_BASELINE = "#A1A1AA"   # zero / break-even reference lines
CHART_POS = "#65A30D"        # above break-even (accent-600, WCAG-safe fill)
CHART_NEG = "#B91C1C"        # below break-even (restrained red — chart context only)
CHART_HEATMAP_HI = "#84CC16" # concentration-heatmap high anchor (white→lime ramp)
