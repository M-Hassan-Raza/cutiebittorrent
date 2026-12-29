"""Every theme builds, and what it builds is complete. No qBittorrent needed: see tests/lab."""

import json
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QFile, QResource, qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QWidget

from cutie import desktop, patches, webui
from cutie.patches import SKIN
from cutie.sources import LATEST, QBITTORRENT, qbittorrent
from cutie.theme import MODES, Mode, load, slugs


@pytest.fixture(scope="session")
def qt() -> QApplication:
    return QApplication(["tests", "-platform", "offscreen"])


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("slug", slugs())
def test_qt_understands_the_whole_stylesheet(slug: str, mode: Mode, qt: QApplication):
    """One mistake, and Qt drops all of it with nothing but a warning."""
    warnings: list[str] = []
    qInstallMessageHandler(lambda kind, context, text: warnings.append(text))
    try:
        qt.setStyleSheet(desktop.files(load(slug), mode)["stylesheet.qss"])
        QWidget().ensurePolished()
    finally:
        qt.setStyleSheet("")
        qInstallMessageHandler(None)
    assert [text for text in warnings if "stylesheet" in text or "property" in text] == []


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("slug", slugs())
def test_desktop_theme_loads_in_qt_and_brings_every_picture_it_uses(
    slug: str, mode: Mode, tmp_path: Path
):
    bundle = desktop.build(load(slug), mode, tmp_path / "not-there-yet")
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
    upstream = qbittorrent(line)[1] / "src/webui/www/translations"
    languages = {path.stem for path in (built / "translations").glob("*.qm")}
    assert languages == {path.stem for path in upstream.glob("webui_*.ts")}
    pages = {path: path.read_text(encoding="utf-8") for path in built.rglob("*.html")}
    assert [p.name for p, html in pages.items() if "</head>" in html and SKIN not in html] == []
    skin = built / "public" / "cutie" / "skin.css"
    used = re.findall(r"url\([\"']?(?!data:)([\w./-]+)", skin.read_text(encoding="utf-8"))
    assert [name for name in used if not _served(built, skin.parent / name)] == []


def test_browsers_cannot_show_the_icons_of_the_previous_theme(tmp_path: Path):
    """They keep images for a week, so an icon that looks different needs another address."""
    mochi = load("mochi")
    recoloured = mochi.dark.model_copy(update={"icon": mochi.dark.accent})
    other = mochi.model_copy(update={"dark": recoloured})
    icon = re.compile(r"images/slow_off\.svg[^\"]*")
    addresses = {
        icon.search(
            (webui.build(t, LATEST, tmp_path / "webui") / "private/index.html").read_text("utf-8")
        )[0]
        for t in (mochi, other)
    }
    assert len(addresses) == 2


def test_webui_build_stops_when_upstream_moved_something_a_theme_relies_on(tmp_path: Path):
    built = webui.build(load("mochi"), LATEST, tmp_path / "webui")
    # Already themed, so the colours it looks for are gone, as after an upstream change.
    with pytest.raises(RuntimeError, match="upstream no longer contains"):
        patches.colour_scripts(LATEST, built / "private")


def _read(resource: str) -> str:
    return bytes(QResource(resource).uncompressedData().data()).decode()


def _served(built: Path, file: Path) -> bool:
    """Whether the server finds this file, looking in private/ before public/ as it does."""
    path = file.resolve().relative_to((built / "public").resolve())
    return any((built / part / path).is_file() for part in ("private", "public"))
