"""Jinja environment shared by the desktop and WebUI templates."""

from coloraide import Color
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cutie.theme import ROOT, THEMES, Theme


def mix(colour: str, other: str, share: float) -> str:
    """`colour` with `share` (0-1) of `other` mixed in, as opaque hex."""
    return Color(colour).mix(other, share, space="srgb").to_string(hex=True)


_env = Environment(
    loader=FileSystemLoader([ROOT / "base", THEMES]),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_env.filters["mix"] = mix


def render_with_signature(template: str, theme: Theme, **extra: object) -> str:
    """The shared template followed by the theme's own additions to it."""
    own = f"{theme.slug}/{template.rsplit('/', 1)[-1]}"
    return render(template, theme, **extra) + "\n" + render(own, theme, **extra)


def render(template: str, theme: Theme, **extra: object) -> str:
    return _env.get_template(template).render(
        theme=theme, look=theme.look, c=theme.palette, **extra
    )
