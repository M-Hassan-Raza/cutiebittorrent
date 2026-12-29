"""Finds areas of a picture in a colour its theme never chose, such as a white field in the dark."""

import re
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageFilter

from cutie.render import mix
from cutie.theme import Mode, Theme

# The share of the picture an area must fill. A text field on a full window is about this much.
SMALLEST = 0.003
# Shadows and soft edges shift a colour by a few steps out of 255.
TOLERANCE = 6
PAIR = re.compile(r"light-dark\(((?:[^(),]|\([^)]*\))+),\s*((?:[^(),]|\([^)]*\))+)\)")
HEX = r"#[0-9A-Fa-f]{6}\b"
GRADIENT = re.compile(r"qlineargradient\([^)]*\)")
SAMPLE = 4  # look at every fourth pixel: areas are larger than that


def colours_of(theme: Theme, mode: Mode, stylesheet: str) -> frozenset[tuple[int, int, int]]:
    """Every opaque colour a theme uses in a mode: its palette, and its stylesheet's mixes."""
    # What belongs to the other mode counts as foreign: it is what would flash at people.
    stylesheet = PAIR.sub(rf"\{1 if mode == 'light' else 2}", stylesheet)
    c = theme.palette(mode)
    palette = c.model_dump().values()
    named = {*palette, *re.findall(HEX, stylesheet)}
    # The bar of downloaded pieces is too narrow for all of them, so qBittorrent blends the two.
    named |= {
        mix(empty, c.progress, step / 20) for empty in (c.line, c.base) for step in range(1, 20)
    }
    if theme.look.icons == "duotone":  # Phosphor fills these at a fifth of their strength
        surfaces = (c.window, c.base, c.raised, c.select)
        named |= {mix(colour, surface, 0.8) for colour in palette for surface in surfaces}
    for gradient in GRADIENT.findall(stylesheet):
        stops = re.findall(HEX, gradient)
        named |= {mix(a, b, step / 20) for a, b in pairwise(stops) for step in range(1, 20)}
    # Everything also appears dimmed, behind a dialog that has to be answered first. qBittorrent
    # shows that shade at 60%.
    for *rgb, share in re.findall(r"--scrim: rgb\((\d+) (\d+) (\d+) / (\d+)%\)", stylesheet):
        shade = "#" + "".join(f"{int(channel):02X}" for channel in rgb)
        named |= {mix(colour, shade, int(share) / 100 * 0.6) for colour in named}
    return frozenset(ImageColor.getrgb(colour) for colour in named)


def shades(picture: Path) -> frozenset[tuple[int, int, int]]:
    """Every colour in a picture."""
    image = _sampled(picture).convert("RGB")
    return frozenset(colour for _, colour in image.getcolors(image.width * image.height))


def _sampled(picture: Path) -> Image.Image:
    full = Image.open(picture).convert("RGBA")
    return full.resize((full.width // SAMPLE, full.height // SAMPLE), Image.Resampling.NEAREST)


def stray(picture: Path, chosen: frozenset[tuple[int, int, int]]) -> list[str]:
    image = _sampled(picture)
    # Only pixels whose neighbours match them are part of an area. This leaves out text and lines.
    spread = ImageChops.difference(
        image.filter(ImageFilter.MaxFilter(3)), image.filter(ImageFilter.MinFilter(3))
    )
    edges = Image.new("L", image.size)
    for channel in spread.split():
        edges = ImageChops.lighter(edges, channel)
    image.paste((0, 0, 0, 0), mask=edges.point(lambda value: 255 if value else 0))
    pixels = image.width * image.height
    return [
        f"#{r:02X}{g:02X}{b:02X} fills {count / pixels:.1%} and is not in the theme"
        for count, (r, g, b, opacity) in sorted(image.getcolors(pixels), reverse=True)
        if opacity
        and count / pixels >= SMALLEST
        and not any(max(abs(r - x), abs(g - y), abs(b - z)) <= TOLERANCE for x, y, z in chosen)
    ]
