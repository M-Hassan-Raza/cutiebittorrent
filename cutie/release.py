"""What a release on GitHub offers: a download per theme, everything in one zip, and its notes."""

import re
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from cutie import sources
from cutie.theme import MODES, ROOT, load, slugs

REPOSITORY = "https://github.com/M-Hassan-Raza/cutiebittorrent"
EVERYTHING = "cutiebittorrent-all-themes.zip"
READ_ME = f"""cutiebittorrent: themes for qBittorrent

desktop/  Themes for the desktop app, a light and a dark file each.
webui/    Themes for the WebUI. They switch between light and dark by themselves.
          Inside each is a folder per qBittorrent version.

How to install them: {REPOSITORY}#install
"""


def package(out: Path) -> list[Path]:
    """Turn a finished build of every theme into the files people download."""
    downloads = []
    with ZipFile(out / EVERYTHING, "w", ZIP_DEFLATED) as everything:
        everything.writestr("README.txt", READ_ME)
        everything.write(ROOT / "LICENSE", "LICENSE")
        for slug in slugs():
            bundles = [out / f"{slug}-{mode}.qbtheme" for mode in MODES]
            webui = out / "webui" / slug
            wanted = [*bundles, *(webui / line for line in sources.QBITTORRENT)]
            if missing := [str(path.relative_to(out)) for path in wanted if not path.exists()]:
                raise FileNotFoundError(f"build {slug} first, it lacks {', '.join(missing)}")
            for bundle in bundles:
                everything.write(bundle, f"desktop/{bundle.name}")
            for file in sorted(webui.rglob("*")):
                everything.write(file, file.relative_to(out))
            archive = shutil.make_archive(str(out / f"{slug}-webui"), "zip", webui)
            downloads += [*bundles, Path(archive)]
    return [*downloads, out / EVERYTHING]


def notes(version: str) -> str:
    """What changed in a version, from the changelog, under a table of its downloads."""
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    section = re.search(
        rf"^## \[{re.escape(version)}\].*?\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)",
        changelog,
        re.MULTILINE | re.DOTALL,
    )
    if not section or not section[1].strip():
        raise LookupError(f"CHANGELOG.md says nothing about {version}")
    files = f"{REPOSITORY}/releases/download/v{version}"
    rows = [
        f"| **{theme.name}** | {theme.summary} "
        f"| [Desktop app, light]({files}/{theme.slug}-light.qbtheme) "
        f"| [Desktop app, dark]({files}/{theme.slug}-dark.qbtheme) "
        f"| [WebUI]({files}/{theme.slug}-webui.zip) |"
        for theme in map(load, slugs())
    ]
    return "\n".join(
        [
            f"**[Download every theme in one zip]({files}/{EVERYTHING})**, or pick your favourite. "
            f"[How to install]({REPOSITORY}#install)",
            "",
            "| Theme | | | | |",
            "| --- | --- | --- | --- | --- |",
            *rows,
            "",
            section[1].strip(),
            "",
        ]
    )
