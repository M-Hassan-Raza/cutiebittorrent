"""Check boxes, radio buttons and arrows, drawn for a theme. Qt stylesheets can only load images."""

from cutie.icons import glyph
from cutie.theme import Theme


def render(theme: Theme) -> dict[str, str]:
    c = theme.palette
    arrows = {
        f"arrow-{side}{suffix}": glyph(theme, f"caret-{side}", colour, weight="bold")
        for side in ("up", "down", "left", "right")
        for suffix, colour in (("", c.icon), ("-off", c.faint))
    }
    return {
        **arrows,
        "close": glyph(theme, "x", c.muted, weight="bold"),
        "close-hover": glyph(theme, "x", c.error, weight="bold"),
        **_boxes(theme),
        **_radios(theme),
    }


def _svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14" '
        f'fill="none">{body}</svg>'
    )


def _boxes(theme: Theme) -> dict[str, str]:
    c = theme.palette
    corner = min(theme.look.radius, 4)

    def box(fill: str, stroke: str, mark: str = "") -> str:
        return _svg(
            f'<rect x="0.5" y="0.5" width="13" height="13" rx="{corner}" fill="{fill}" '
            f'stroke="{stroke}"/>{mark}'
        )

    def tick(colour: str) -> str:
        return (
            f'<path d="M3.5 7.3 L6 9.8 L10.6 4.6" stroke="{colour}" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def dash(colour: str) -> str:
        return f'<path d="M4 7 L10 7" stroke="{colour}" stroke-width="1.8" stroke-linecap="round"/>'

    return {
        "check-off": box(c.base, c.outline),
        "check-hover": box(c.base, c.accent),
        "check-on": box(c.accent, c.accent, tick(c.on_accent)),
        "check-mixed": box(c.accent, c.accent, dash(c.on_accent)),
        "check-off-disabled": box(c.window, c.line),
        "check-on-disabled": box(c.line, c.line, tick(c.faint)),
        "check-mixed-disabled": box(c.line, c.line, dash(c.faint)),
    }


def _radios(theme: Theme) -> dict[str, str]:
    c = theme.palette

    def ring(fill: str, stroke: str, dot: str = "") -> str:
        inner = f'<circle cx="7" cy="7" r="2.8" fill="{dot}"/>' if dot else ""
        return _svg(f'<circle cx="7" cy="7" r="6.5" fill="{fill}" stroke="{stroke}"/>{inner}')

    return {
        "radio-off": ring(c.base, c.outline),
        "radio-hover": ring(c.base, c.accent),
        "radio-on": ring(c.accent, c.accent, c.on_accent),
        "radio-off-disabled": ring(c.window, c.line),
        "radio-on-disabled": ring(c.line, c.line, c.faint),
    }
