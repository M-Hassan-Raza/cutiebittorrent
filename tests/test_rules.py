"""The house rules a theme has to follow, for what the build itself cannot notice."""

import gzip
import re
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from cutie.render import render
from cutie.theme import MODES, ROOT, THEMES, Mode, Theme, load, slugs
from tests.lab.stray import colours_of, stray

SHEETS = [
    *(ROOT / "base").rglob("*.j2"),
    *THEMES.glob("*/*.j2"),
]
SCENE_LIMIT = 40_000  # bytes as qBittorrent sends it, compressed: less than one font file


def _name(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


@pytest.mark.parametrize("sheet", SHEETS, ids=_name)
def test_colours_come_from_the_palette(sheet: Path):
    """A colour written by hand skips the contrast check, and stays when the palette changes."""
    source = re.sub(r"url\([\"']?#[\w-]+[\"']?\)", "", sheet.read_text(encoding="utf-8"))
    if sheet.name == "tokens.css.j2":  # shadows are black or brown at some opacity, named once
        source = re.sub(r"--(?:shadow|scrim):.*", "", source)
    invented = re.findall(r"#[0-9A-Fa-f]{3,8}\b(?![-\w])|\b(?:rgb|hsl)a?\([^)]*\)", source)
    assert invented == [], "use {{ c.name }}, or mix two with {{ c.one | mix(c.other, 0.3) }}"


@pytest.mark.parametrize("sheet", SHEETS, ids=_name)
def test_no_coloured_side_bars(sheet: Path):
    bars = re.findall(
        r"border-(?:left|right|inline-start|inline-end)(?:-width)?:\s*(?:[2-9]|\d\d)px[^;]*;",
        sheet.read_text(encoding="utf-8"),
    )
    assert bars == [], "mark things with a background or a full outline instead"


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("slug", slugs())
def test_login_scene_is_only_a_picture(slug: str, mode: Mode):
    """It is shown before login, so it must not run anything or call anyone."""
    theme = load(slug)
    scene = render(f"themes/{slug}/scene-{mode}.svg.j2", theme, theme.palette(mode))
    assert len(gzip.compress(scene.encode(), 6)) <= SCENE_LIMIT
    found = re.findall(
        r"<script|<foreignObject|\bon\w+=|javascript:|@import|(?:href|src)=[\"'](?!#)|url\([\"']?(?!#)",
        scene,
        re.IGNORECASE,
    )
    assert found == []


def test_unreadable_palette_is_refused_by_name():
    mochi = load("mochi").model_dump()
    mochi["dark"]["text"] = mochi["dark"]["window"]
    with pytest.raises(ValueError, match="dark: text on window"):
        Theme(**mochi)


def test_lab_notices_one_text_field_the_theme_missed(tmp_path: Path):
    theme = load("mochi")
    picture = tmp_path / "window.png"
    image = Image.new("RGB", (2720, 1640), theme.light.window)
    image.save(picture)
    assert stray(picture, colours_of(theme, "light", "")) == []
    ImageDraw.Draw(image).rectangle((400, 60, 800, 112), fill="#1E1E1E")
    image.save(picture)
    assert len(stray(picture, colours_of(theme, "light", ""))) == 1
