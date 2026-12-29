"""Recoloured Phosphor glyphs, keyed by qBittorrent icon id."""

import tomllib

from cutie import sources
from cutie.render import Colours
from cutie.theme import ROOT, Theme

# Lets a picture follow the page it is on. Without it, `light-dark()` always picks light.
BOTH_MODES = 'style="color-scheme: light dark"'


def render(theme: Theme, c: Colours) -> dict[str, str]:
    """Every mapped icon as SVG source in the theme's weight and colours."""
    mapping = tomllib.loads((ROOT / "icons" / "icons.toml").read_text(encoding="utf-8"))
    return {
        icon_id: glyph(theme, name, getattr(c, colour))
        for icon_id, (name, colour) in mapping.items()
    }


def glyph(theme: Theme, name: str, colour: str, weight: str | None = None) -> str:
    weight = weight or theme.look.icons
    filename = name if weight == "regular" else f"{name}-{weight}"
    svg = (sources.phosphor() / "assets" / weight / f"{filename}.svg").read_text(encoding="utf-8")
    # An explicit size matters: Qt and CSS backgrounds both use it as the icon's natural size.
    svg = svg.replace("<svg ", f'<svg width="24" height="24" {BOTH_MODES} ', 1)
    return svg.replace("currentColor", colour)
