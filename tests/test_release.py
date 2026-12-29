"""What people download from a release is complete, and its notes point at it."""

import re
from pathlib import Path
from zipfile import ZipFile

import pytest

from cutie import desktop, release, webui
from cutie.sources import QBITTORRENT
from cutie.theme import MODES, ROOT, load, slugs


def test_release_has_every_theme_for_both_apps_and_notes_that_link_to_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(release, "slugs", lambda: ["mochi"])
    mochi = load("mochi")
    for mode in MODES:
        desktop.build(mochi, mode, tmp_path)
    with pytest.raises(FileNotFoundError, match="build mochi first"):
        release.package(tmp_path)
    for line in QBITTORRENT:
        webui.build(mochi, line, tmp_path / "webui" / "mochi" / line)
    downloads = {path.name: path for path in release.package(tmp_path)}

    with ZipFile(downloads[release.EVERYTHING]) as everything:
        names = set(everything.namelist())
    pages = {f"webui/mochi/{line}/public/index.html" for line in QBITTORRENT}
    assert {"desktop/mochi-light.qbtheme", "desktop/mochi-dark.qbtheme", "LICENSE", *pages} <= names
    with ZipFile(downloads["mochi-webui.zip"]) as one:
        assert {page.removeprefix("webui/mochi/") for page in pages} <= set(one.namelist())

    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text("## [1.1.0] - 2027-01-01\n\n- New.\n\n## [1.0.0] - 2026-12-31\n\n- Old.\n")
    monkeypatch.setattr(release, "ROOT", tmp_path)
    notes = release.notes("1.1.0")
    assert "- New." in notes and "- Old." not in notes
    assert set(re.findall(r"/v1\.1\.0/([^)]+)", notes)) == downloads.keys()
    with pytest.raises(LookupError):
        release.notes("9.9.9")


def test_readme_shows_every_theme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme == release.gallery(readme), "run `uv run cutie readme`"
    missing = [slug for slug in slugs() if not (ROOT / "docs" / f"{slug}.webp").exists()]
    assert not missing, "run `uv run python -m tests.lab gallery <slug>` for each"
