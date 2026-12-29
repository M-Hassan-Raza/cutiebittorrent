"""Look at themes on the real qBittorrent: `uv run python -m tests.lab --help`.

Needs Docker, Google Chrome, and for the desktop app the images described in tests/desktop.
"""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Annotated

import typer
from playwright.sync_api import sync_playwright

from cutie import desktop as desktop_theme
from cutie import webui
from cutie.theme import Theme, load, slugs
from tests.lab import desktop as desktop_app
from tests.lab import lab
from tests.lab.sheet import contact_sheet
from tests.lab.shoot import Walk, login, walk
from tests.lab.stray import colours_of, stray
from tests.lab.webui_screens import open_app

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False)
BUILT = lab.ROOT / "dist"
SHOTS = lab.ROOT / "tests" / "shots"
# Themes are tested on a system set to the other mode, where anything they miss stands out.
OPPOSITE = {"dark": "light", "light": "dark"}
AT_ONCE = 2  # clients running side by side; more only makes each of them slower


@app.command()
def up() -> None:
    """Start the private swarm the other commands download from."""
    lab.start_swarm()


@app.command()
def down() -> None:
    """Remove every container of the lab."""
    lab.tear_down()


@app.command()
def web(
    theme: str,
    line: Annotated[list[str] | None, typer.Option(help="Default: every line")] = None,
    screen: Annotated[list[str] | None, typer.Option(help="Default: every screen")] = None,
) -> None:
    """Build a theme's WebUI, open its screens, and report everything that is wrong."""
    worn = load(theme)

    def check(line: str) -> tuple[str, dict[str, list[str]]]:
        built = webui.build(worn, line, BUILT / "webui" / theme / line)
        out = SHOTS / "web" / theme / line
        painted = [p for p in built.rglob("cutie/*") if p.suffix in (".css", ".svg")]
        chosen = colours_of(worn, "".join(p.read_text(encoding="utf-8") for p in painted))
        with lab.web_client(line, built) as url:
            target = Walk(url, line, out, OPPOSITE[worn.mode], chosen)
            problems = walk(target, screen or ())
        if not screen:
            with lab.web_client(line, built, login=True) as url:
                problems |= login(replace(target, url=url))
        return line, problems

    failed = False
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for name, problems in pool.map(check, line or lab.NOX_VERSIONS):
            typer.echo(f"{theme} on {name}: {'problems' if problems else 'clean'}")
            _report(problems)
            failed |= bool(problems)
    if failed:
        raise typer.Exit(1)


@app.command()
def desktop(
    theme: str,
    version: Annotated[list[str] | None, typer.Option(help="Default: every version")] = None,
) -> None:
    """Photograph every window of the desktop app in a theme, and report foreign colours."""
    worn = load(theme)
    built = desktop_theme.build(worn, BUILT)

    def photograph(version: str) -> tuple[str, list[Path]]:
        out = SHOTS / "desktop" / theme / version
        return version, desktop_app.photograph(version, out, built, scheme=OPPOSITE[worn.mode])

    with ThreadPoolExecutor(AT_ONCE) as pool:
        _judge(worn, pool.map(photograph, version or desktop_app.VERSIONS))


@app.command()
def native(
    theme: str,
    line: Annotated[list[str] | None, typer.Option(help="Default: every line")] = None,
) -> None:
    """Draw qBittorrent's dialogs in this system's own style, and report foreign colours."""
    from tests.lab import native as native_style  # Qt, which only this command needs

    worn = load(theme)
    bundle = desktop_theme.build(worn, BUILT)

    def photograph(line: str) -> tuple[str, list[Path]]:
        out = SHOTS / "native" / theme / line
        return line, native_style.photograph(bundle, line, out, OPPOSITE[worn.mode])

    _judge(worn, map(photograph, line or lab.NOX_VERSIONS))


def _judge(theme: Theme, runs: Iterable[tuple[str, list[Path]]]) -> None:
    """Report the pictures of the desktop app that show a colour the theme never chose."""
    chosen = colours_of(theme, desktop_theme.files(theme)["stylesheet.qss"])
    failed = False
    for name, pictures in runs:
        problems = {p.stem: found for p in pictures if (found := stray(p, chosen))}
        typer.echo(f"{theme.slug} on {name}: {len(pictures)} pictures")
        _report(problems)
        failed |= bool(problems)
    if failed:
        raise typer.Exit(1)


def _report(problems: dict[str, list[str]]) -> None:
    for where, lines in problems.items():
        typer.echo("\n".join([f"  {where}", *(f"    {text}" for text in lines)]))


@app.command()
def gallery(theme: list[str] = typer.Argument(None)) -> None:  # noqa: B008
    """Photograph the main window of every theme, and put them on one sheet."""
    out = SHOTS / "gallery"
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for slug in theme or slugs():
            built = webui.build(load(slug), "5.3", BUILT / "webui" / slug / "5.3")
            with lab.web_client("5.3", built) as url:
                page = browser.new_page(
                    viewport={"width": 1360, "height": 820}, device_scale_factor=2
                )
                open_app(page, url)
                shots.append(Path(out / f"{slug}.png"))
                page.screenshot(path=shots[-1])
                page.close()
    typer.echo(contact_sheet(shots, out / "all.png", columns=2, width=1200))


if __name__ == "__main__":
    app()
