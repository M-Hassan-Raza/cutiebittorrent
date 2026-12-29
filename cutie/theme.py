"""The theme model: what a `themes/<slug>/theme.toml` may contain, and the contrast it must meet."""

import tomllib
from pathlib import Path
from typing import Annotated, Literal, Self

from coloraide import Color
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ROOT = Path(__file__).resolve().parent.parent
THEMES = ROOT / "themes"

Hex = Annotated[str, StringConstraints(pattern=r"^#[0-9A-F]{6}$")]

STATES = (
    "downloading",
    "seeding",
    "stalled",
    "queued",
    "checking",
    "stopped",
    "completed",
    "error",
    "warning",
)

Mode = Literal["light", "dark"]
MODES: tuple[Mode, ...] = ("light", "dark")

# WCAG AA: 4.5 for text, 3.0 for controls and other meaningful non-text marks.
TEXT, MARK = 4.5, 3.0


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Palette(Strict):
    """Every colour a theme uses. Templates may only mix these, never introduce new ones."""

    window: Hex  # toolbar, sidebar, dialogs
    base: Hex  # lists, tables, inputs
    alt: Hex  # zebra rows
    raised: Hex  # menus, buttons, headers
    line: Hex  # dividers
    outline: Hex  # control borders
    text: Hex
    muted: Hex
    faint: Hex  # disabled
    icon: Hex
    accent: Hex
    accent_hover: Hex
    on_accent: Hex
    accent2: Hex
    hover: Hex
    select: Hex
    on_select: Hex
    progress: Hex
    on_progress: Hex
    downloading: Hex
    seeding: Hex
    stalled: Hex
    queued: Hex
    checking: Hex
    stopped: Hex
    completed: Hex
    error: Hex
    warning: Hex

    def contrast_failures(self) -> list[str]:
        surfaces = ("window", "base", "alt", "raised")
        rules = [
            *((fg, bg, TEXT) for fg in ("text", "muted") for bg in surfaces),
            *((state, bg, TEXT) for state in STATES for bg in ("base", "alt")),
            *((fg, bg, MARK) for fg in (*STATES, "icon", "accent2") for bg in ("select", "hover")),
            *((fg, bg, MARK) for fg in ("icon", "accent2") for bg in surfaces),
            ("text", "hover", TEXT),
            ("on_select", "select", TEXT),
            ("on_select", "hover", TEXT),
            ("on_accent", "accent", TEXT),
            ("on_accent", "accent_hover", TEXT),
            ("on_progress", "progress", TEXT),
            ("progress", "base", MARK),
            *(("outline", bg, MARK) for bg in ("window", "base", "raised")),
            *(("accent", bg, TEXT) for bg in ("window", "base", "alt")),  # links
        ]
        return [
            f"{fg} on {bg}: {ratio:.2f} < {minimum}"
            for fg, bg, minimum in rules
            if (ratio := Color(getattr(self, fg)).contrast(getattr(self, bg))) < minimum
        ]


class Font(Strict):
    """A Fontsource package, pinned by checksum. Used by the WebUI only: Qt can't load fonts."""

    family: str
    package: str
    version: str
    sha256: str
    weights: tuple[int, ...] = ()  # empty means a variable font


class Look(Strict):
    radius: Annotated[int, Field(ge=0, le=14)]
    tabs: Literal["underline", "pill", "block"]
    progress: Literal["solid", "striped", "segmented"]
    headings: Literal["plain", "caps"]
    icons: Literal["light", "regular", "bold", "fill", "duotone"]


class Theme(Strict):
    slug: str
    name: str
    inspired_by: str
    summary: str
    credit: str | None = None
    look: Look
    light: Palette
    dark: Palette
    font: Font
    heading_font: Font | None = None

    @model_validator(mode="after")
    def readable(self) -> Self:
        failures = [
            f"{mode}: {failure}"
            for mode in MODES
            for failure in self.palette(mode).contrast_failures()
        ]
        if failures:
            raise ValueError("unreadable colours: " + "; ".join(failures))
        return self

    def palette(self, mode: Mode) -> Palette:
        return self.light if mode == "light" else self.dark

    @property
    def fonts(self) -> list[Font]:
        return [f for f in (self.font, self.heading_font) if f]


def load(slug: str) -> Theme:
    return Theme(
        slug=slug, **tomllib.loads((THEMES / slug / "theme.toml").read_text(encoding="utf-8"))
    )


def slugs() -> list[str]:
    return sorted(p.parent.name for p in THEMES.glob("*/theme.toml"))
