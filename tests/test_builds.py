"""Every theme builds, and what it builds is complete. No qBittorrent needed: see tests/lab."""

import json
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QFile, QResource

from cutie import desktop, patches, webui
from cutie.sources import QBITTORRENT
from cutie.theme import load, slugs


@pytest.mark.parametrize("slug", slugs())
def test_desktop_theme_loads_in_qt_and_brings_every_picture_it_uses(slug: str, tmp_path: Path):
    bundle = desktop.build(load(slug), tmp_path / "not-there-yet")
    root = f"/{slug}"
    assert QResource.registerResource(str(bundle), root)
    try:
        json.loads(_read(f":{root}/config.json"))
        used = re.findall(r"url\(:/uitheme/([^)]+)\)", _read(f":{root}/stylesheet.qss"))
        assert used
        assert [name for name in used if not QFile.exists(f":{root}/{name}")] == []
    finally:
        QResource.unregisterResource(str(bundle), root)


@pytest.mark.parametrize("line", QBITTORRENT)
@pytest.mark.parametrize("slug", slugs())
def test_webui_is_one_qbittorrent_accepts_and_brings_every_file_it_uses(
    slug: str, line: str, tmp_path: Path
):
    built = webui.build(load(slug), line, tmp_path / "webui")
    assert (built / "public" / "index.html").is_file()  # or qBittorrent refuses to start
    assert (built / "private" / "index.html").is_file()
    assert any((built / "translations").glob("*.qm"))
    skin = built / "public" / "cutie" / "skin.css"
    used = re.findall(r"url\([\"']?(?!data:)([\w./-]+)", skin.read_text(encoding="utf-8"))
    assert [name for name in used if not _served(built, skin.parent / name)] == []


def test_webui_build_stops_when_upstream_moved_something_a_theme_relies_on(tmp_path: Path):
    built = webui.build(load("mochi"), "5.3", tmp_path / "webui")
    # Already themed, so the colours it looks for are gone, as after an upstream change.
    with pytest.raises(RuntimeError, match="upstream no longer contains"):
        patches.colour_scripts(load("mochi"), "5.3", built / "private")


def _read(resource: str) -> str:
    return bytes(QResource(resource).uncompressedData().data()).decode()


def _served(built: Path, file: Path) -> bool:
    """Whether the server finds this file, looking in private/ before public/ as it does."""
    path = file.resolve().relative_to((built / "public").resolve())
    return any((built / part / path).is_file() for part in ("private", "public"))
