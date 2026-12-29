"""Builds a WebUI folder: qBittorrent's own WebUI for one release line, wearing a theme.

An alternative WebUI replaces the built-in one completely, scripts included, and those scripts
change with every minor release. So a theme is never a fork: it is the matching upstream WebUI
plus one stylesheet, icons, fonts and the few script colours below.
"""

import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cutie import icons, notices, patches, sources
from cutie.render import both, render, render_with_signature
from cutie.theme import MODES, Theme


def build(theme: Theme, line: str, out: Path) -> Path:
    version, source = sources.qbittorrent(line)
    out.parent.mkdir(parents=True, exist_ok=True)
    # A build that fails leaves the previous one alone.
    with tempfile.TemporaryDirectory(dir=out.parent) as staging:
        built = Path(staging) / out.name
        _assemble(theme, line, version, source, built)
        if out.exists():
            shutil.rmtree(out)
        built.rename(out)
    return out


def stylesheet(theme: Theme, line: str) -> str:
    """Our own rules, without the fonts and the upstream rules that a build puts before them."""
    return render_with_signature("base/webui/skin.css.j2", theme, both(theme), line=line)


def _assemble(theme: Theme, line: str, version: str, source: Path, out: Path) -> None:
    www = source / "src" / "webui" / "www"
    for part in ("public", "private"):
        shutil.copytree(www / part, out / part)

    shutil.copytree(_translations(www / "translations"), out / "translations")
    _icons(theme, out)
    # The server falls back from private/ to public/, so one copy serves the login page too.
    skin = out / "public" / "cutie"
    skin.mkdir()
    before = _fonts(theme, skin) + "\n\n" + patches.absorb_late_stylesheets(out / "private")
    (skin / "skin.css").write_text(f"{before}\n\n{stylesheet(theme, line)}", encoding="utf-8")
    for mode in MODES:
        scene = render(f"themes/{theme.slug}/scene-{mode}.svg.j2", theme, theme.palette(mode))
        (skin / f"scene-{mode}.svg").write_text(scene, encoding="utf-8")
    c = both(theme)
    for name, colour in (("chevron", c.icon), ("chevron-off", c.faint)):
        arrow = icons.glyph(theme, "caret-down", colour, weight="bold")
        (skin / f"{name}.svg").write_text(arrow, encoding="utf-8")
    patches.link_skin(theme, out)
    patches.colour_scripts(line, out / "private")
    patches.follow_mode(line, out / "private")
    patches.stamp_images(out)

    (out / "LICENSES.txt").write_text(
        notices.text(theme, fonts=True, qbittorrent=version), encoding="utf-8"
    )
    shutil.copy(source / "COPYING.GPLv2", out)


def _translations(source: Path) -> Path:
    """Compile upstream's translations, without which the WebUI would be English-only.

    They are the same for every theme, so the result is kept beside the source.
    """
    target = source.with_name("translations-compiled")
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=source.parent) as staging:
            compiled = Path(staging) / target.name
            compiled.mkdir()

            def compile_one(ts: Path) -> None:
                qm = compiled / f"{ts.stem}.qm"
                subprocess.run(["pyside6-lrelease", "-silent", str(ts), "-qm", str(qm)], check=True)

            with ThreadPoolExecutor() as pool:
                list(pool.map(compile_one, source.glob("webui_*.ts")))
            try:
                compiled.rename(target)
            except OSError:  # another build finished them first
                if not target.exists():
                    raise
    return target


def _icons(theme: Theme, out: Path) -> None:
    c = both(theme)
    drawn = {
        **icons.render(theme, c),
        "collapse": icons.glyph(theme, "caret-down", c.muted, weight="bold"),
        "handle-icon": _dots(8, 20, [(4, 6), (4, 10), (4, 14)], c.outline),
        "handle-icon-horizontal": _dots(20, 6, [(6, 3), (10, 3), (14, 3)], c.outline),
        "toolbox-divider": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="20" '
            f"{icons.BOTH_MODES}>"
            f'<path d="M0 0h1v20H0z" fill="{c.line}"/></svg>'
        ),
        "arrow-right": icons.glyph(theme, "caret-right", c.muted, weight="bold"),
        "spinner": render("base/webui/spinner.svg.j2", theme, c),
        "L": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" '
            f"{icons.BOTH_MODES}>"
            f'<path d="M7.5 0v9M7 8.5h11" stroke="{c.faint}" stroke-dasharray="1 1"/></svg>'
        ),
    }
    for name, svg in drawn.items():
        path = out / "private" / "images" / f"{name}.svg"
        if path.exists():  # each release line ships a slightly different set
            path.write_text(svg, encoding="utf-8")
    patches.replace_gifs(out / "private", drawn)


def _dots(width: int, height: int, centres: list[tuple[int, int]], colour: str) -> str:
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="1"/>' for x, y in centres)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f"{icons.BOTH_MODES}>"
        f'<g fill="{colour}">{dots}</g></svg>'
    )


def _fonts(theme: Theme, skin: Path) -> str:
    """Copy the theme's fonts and return their @font-face rules, for every script they cover.

    The packages describe each file and its characters in their own CSS, so that is what we use.
    Japanese is left to the system: it is hundreds of files.
    """
    rules = []
    for font in theme.fonts:
        package = sources.font(font)
        sheets = [f"{weight}.css" for weight in font.weights] or ["index.css"]
        for sheet in sheets:
            for rule in re.findall(
                r"@font-face \{.*?\}", (package / sheet).read_text(encoding="utf-8"), re.DOTALL
            ):
                file = re.search(r"\./files/([\w.-]+\.woff2)", rule)[1]
                if "-japanese-" in file or re.search(r"-\d+-\d+-normal", file):
                    continue
                shutil.copy(package / "files" / file, skin)
                rule = re.sub(r"font-family: .*?;", f'font-family: "{font.family}";', rule)
                rule = re.sub(r"font-display: \w+;", "font-display: fallback;", rule)
                rules.append(re.sub(r"src: .*?;", f'src: url("{file}") format("woff2");', rule))
        if not rules:
            raise RuntimeError(f"{font.package} describes no fonts the way it used to")
    return "\n\n".join(rules)
