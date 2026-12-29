"""Builds a `.qbtheme`: a Qt resource bundle of a stylesheet, a colour config and icons."""

import json
import os
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from cutie import controls, icons, notices
from cutie.render import render_with_signature
from cutie.theme import Mode, Palette, Theme

# qBittorrent's transfer list states, grouped by the palette colour that shows them.
# "Paused*" are the 4.6 names for what 5.0 renamed "Stopped*".
STATE_IDS = {
    "downloading": [
        "Downloading",
        "ForcedDownloading",
        "DownloadingMetadata",
        "ForcedDownloadingMetadata",
    ],
    "seeding": ["Uploading", "ForcedUploading"],
    "stalled": ["StalledDownloading", "StalledUploading"],
    "queued": ["QueuedDownloading", "QueuedUploading"],
    "checking": ["CheckingDownloading", "CheckingUploading", "CheckingResumeData", "Moving"],
    "stopped": ["StoppedDownloading", "PausedDownloading"],
    "completed": ["StoppedUploading", "PausedUploading"],
    "error": ["MissingFiles", "Error"],
}


def files(theme: Theme, mode: Mode) -> dict[str, str]:
    """The unpacked theme, by path. qBittorrent can also load this folder through config.json."""
    c = theme.palette(mode)
    return {
        "stylesheet.qss": render_with_signature("base/desktop/stylesheet.qss.j2", theme, c),
        "config.json": json.dumps({"colors": _colours(c)}, indent=2),
        "LICENSES.txt": notices.text(theme),
        **{f"icons/{name}.svg": svg for name, svg in icons.render(theme, c).items()},
        **{f"controls/{name}.svg": svg for name, svg in controls.render(theme, c).items()},
    }


def build(theme: Theme, mode: Mode, out: Path) -> Path:
    """One bundle per mode: a Qt stylesheet has no way to hold the colours of both."""
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{theme.slug}-{mode}.qbtheme"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        contents = files(theme, mode)
        for name, text in contents.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        entries = "".join(f"<file>{escape(name)}</file>" for name in sorted(contents))
        qrc = root / "theme.qrc"
        qrc.write_text(f'<RCC><qresource prefix="/">{entries}</qresource></RCC>', encoding="utf-8")
        # zlib and format 2 load on every Qt that qBittorrent 4.6+ ships with. rcc's default,
        # zstd, silently fails on builds of Qt compiled without it.
        subprocess.run(
            [
                *("pyside6-rcc", "--binary", "--format-version", "2", "--compress-algo", "zlib"),
                *("-o", str(target), str(qrc)),
            ],
            check=True,
            env={**os.environ, "QT_RCC_SOURCE_DATE_OVERRIDE": "0"},
        )
    return target


def _colours(c: Palette) -> dict[str, str]:
    disabled = ("WindowText", "Text", "ToolTipText", "BrightText", "HighlightedText", "ButtonText")
    return {
        "Palette.Window": c.window,
        "Palette.WindowText": c.text,
        "Palette.Base": c.base,
        "Palette.AlternateBase": c.alt,
        "Palette.Text": c.text,
        "Palette.ToolTipBase": c.raised,
        "Palette.ToolTipText": c.text,
        "Palette.BrightText": c.error,
        # Qt tints the icons of selected rows with this. The rows themselves get c.select.
        "Palette.Highlight": c.accent,
        "Palette.HighlightedText": c.on_accent,
        "Palette.Button": c.raised,
        "Palette.ButtonText": c.text,
        "Palette.Link": c.accent,
        "Palette.LinkVisited": c.accent2,
        "Palette.Light": c.outline,
        "Palette.Midlight": c.line,
        "Palette.Mid": c.line,
        "Palette.Dark": c.outline,
        "Palette.Shadow": c.base,
        **{f"Palette.{role}Disabled": c.faint for role in disabled},
        **{
            f"TransferList.{state}": getattr(c, colour)
            for colour, states in STATE_IDS.items()
            for state in states
        },
        "Log.TimeStamp": c.muted,
        "Log.Normal": c.text,
        "Log.Info": c.seeding,
        "Log.Warning": c.warning,
        "Log.Critical": c.error,
        "Log.BannedPeer": c.error,
        "RSS.ReadArticle": c.stopped,
        "RSS.UnreadArticle": c.accent,
        "PiecesBar.Border": c.outline,
        "PiecesBar.Piece": c.progress,
        "PiecesBar.PartialPiece": c.accent2,
        "PiecesBar.MissingPiece": c.line,
        "ProgressBar": c.progress,
    }
