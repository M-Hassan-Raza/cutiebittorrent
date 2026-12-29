"""What a release on GitHub offers: a download per theme, everything in one zip, its notes, and the
README's gallery that links to them."""

import re
import shutil
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from cutie import sources
from cutie.theme import MODES, ROOT, Theme, load, slugs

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


def gallery(readme: str) -> str:
    """The README with a picture and the downloads of every theme between its two markers.

    Themes that share an inspiration stand together, the largest family first.
    """
    themes = [load(slug) for slug in slugs()]
    sizes = Counter(theme.inspired_by for theme in themes)
    families = [name for name, size in sizes.most_common() if size > 1]
    sections = [
        (f"Inspired by {name}", [theme for theme in themes if theme.inspired_by == name])
        for name in families
    ]
    sections.append(("One of a kind", [t for t in themes if t.inspired_by not in families]))
    text = "\n\n".join(f"### {title}\n\n{_table(members)}" for title, members in sections)
    start, end = "<!-- themes: uv run cutie readme -->", "<!-- /themes -->"
    before, _, rest = readme.partition(start)
    after = rest.partition(end)[2]
    if not after:
        raise LookupError(f"README.md lacks {start} or {end}")
    return f"{before}{start}\n\n{text}\n\n{end}{after}"


def _table(themes: list[Theme]) -> str:
    cells = [_cell(theme) for theme in themes]
    rows = ["\n".join(cells[i : i + 2]) for i in range(0, len(cells), 2)]
    return "<table>\n<tr>\n" + "\n</tr>\n<tr>\n".join(rows) + "\n</tr>\n</table>"


def _cell(theme: Theme) -> str:
    files = f"{REPOSITORY}/releases/latest/download/{theme.slug}"
    return (
        f'<td width="50%" valign="top"><img src="docs/{theme.slug}.webp" '
        f'alt="{theme.name}: login page and main window, light and dark"><br>'
        f"<b>{theme.name}</b><br>{theme.summary}<br><b>Download:</b> Desktop app, "
        f'<a href="{files}-light.qbtheme">light</a> or <a href="{files}-dark.qbtheme">dark</a>, '
        f'or <a href="{files}-webui.zip">WebUI</a></td>'
    )
