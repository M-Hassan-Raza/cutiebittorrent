"""Jinja environment shared by the desktop and WebUI templates."""

from types import SimpleNamespace

from coloraide import Color
from jinja2 import FileSystemLoader, StrictUndefined
from jinja2.sandbox import SandboxedEnvironment

from cutie.theme import MODES, ROOT, STATES, Palette, Theme


class Both(str):
    """A colour of the light palette and its counterpart, written so that browsers pick one."""

    light: str
    dark: str

    def __new__(cls, light: str, dark: str) -> "Both":
        both = super().__new__(cls, f"light-dark({light}, {dark})")
        both.light, both.dark = light, dark
        return both


def both(theme: Theme) -> SimpleNamespace:
    """A theme's two palettes as one, for the WebUI, where a page can change its mode."""
    light, dark = theme.light.model_dump(), theme.dark.model_dump()
    return SimpleNamespace(**{name: Both(light[name], dark[name]) for name in light})


def mix(colour: str, other: str, share: float) -> str:
    """`colour` with `share` (0-1) of `other` mixed in, as opaque hex."""
    if isinstance(colour, Both) and isinstance(other, Both):
        return Both(mix(colour.light, other.light, share), mix(colour.dark, other.dark, share))
    return Color(colour).mix(other, share, space="srgb").to_string(hex=True)


def alpha(colour: str, share: float) -> str:
    """`colour` at `share` (0-1) of its strength, in the one notation CSS, SVG and Qt all read."""
    if isinstance(colour, Both):
        return Both(alpha(colour.light, share), alpha(colour.dark, share))
    red, green, blue = (round(channel * 255) for channel in Color(colour).coords())
    return f"rgba({red}, {green}, {blue}, {share:.1%})"


# Sandboxed, because themes come from strangers and their templates run on whoever builds them.
_env = SandboxedEnvironment(
    loader=FileSystemLoader(ROOT),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_env.filters |= {"alpha": alpha, "mix": mix}
_env.globals |= {"MODES": MODES, "STATES": STATES}


type Colours = Palette | SimpleNamespace  # one mode's palette, or `both`


def render_with_signature(template: str, theme: Theme, c: Colours, **extra: object) -> str:
    """The shared template followed by the theme's own additions to it."""
    own = f"themes/{theme.slug}/{template.rsplit('/', 1)[-1]}"
    return render(template, theme, c, **extra) + "\n" + render(own, theme, c, **extra)


def render(template: str, theme: Theme, c: Colours, **extra: object) -> str:
    return _env.get_template(template).render(theme=theme, look=theme.look, c=c, **extra)
