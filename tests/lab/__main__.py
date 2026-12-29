"""Look at themes on the real qBittorrent: `uv run python -m tests.lab --help`.

Needs Docker and Google Chrome. The desktop app comes in images it builds from tests/desktop.
"""

import json
import shutil
import subprocess
import sys
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Annotated

import typer
from jinja2 import TemplateError
from playwright.sync_api import sync_playwright

from cutie import desktop as desktop_theme
from cutie import webui
from cutie.sources import LATEST, QBITTORRENT
from cutie.theme import MODES, Mode, Theme, load, slugs
from tests.lab import desktop as desktop_app
from tests.lab import lab
from tests.lab.sheet import cover
from tests.lab.shoot import Walk, login, walk
from tests.lab.stray import colours_of, stray
from tests.lab.webui_screens import DEVICES, SCREENS, open_app

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False)
BUILT = lab.ROOT / "dist"
SHOTS = lab.ROOT / "tests" / "shots"
# Desktop themes are tested on a system in the other mode, where anything they miss stands out.
OPPOSITE = {"dark": "light", "light": "dark"}
type Run = tuple[str, list[Path]]  # a version, and its pictures
AT_ONCE = 2  # clients running side by side; more only makes each of them slower


@app.command("try")
def try_on(
    theme: str,
    line: Annotated[str, typer.Option(help="qBittorrent release line")] = LATEST,
) -> None:
    """Open a real WebUI in a theme, full of pretend torrents. Enter rebuilds it, Ctrl+C ends it."""
    lab.need_swarm()
    served = BUILT / "try" / theme / line
    webui.build(load(theme), line, served)
    with lab.web_client(line, served) as url:
        typer.launch(url)
        typer.echo(f"{theme} is at {url}")
        while True:
            try:
                input("Change something in themes/ or base/, then press Enter. Ctrl+C to stop. ")
            except (KeyboardInterrupt, EOFError):
                typer.echo("\nCleaning up.")
                return
            try:
                fresh = webui.build(load(theme), line, BUILT / "try" / theme / "next")
            except (ValueError, TemplateError) as mistake:
                typer.echo(f"Not rebuilt. {mistake}")
                continue
            # Into the same folder, which the running qBittorrent has open.
            shutil.copytree(fresh, served, dirs_exist_ok=True)
            typer.echo("Rebuilt. Reload the page without its cache (Shift+reload).")


@app.command()
def check(theme: Annotated[list[str] | None, typer.Argument(help="Default: all")] = None) -> None:
    """Everything a pull request has to pass, with a way forward for whatever does not."""
    python = [sys.executable, "-m"]
    lab_command = [*python, "tests.lab"]
    steps = [
        ("Code style", [*python, "ruff", "check", "."], "uv run ruff check --fix ."),
        ("Formatting", [*python, "ruff", "format", "--check", "."], "uv run ruff format ."),
        ("Builds and rules", [*python, "pytest", "-q"], "the lines starting with E say what"),
    ]
    for slug in theme or slugs():
        shots = f"tests/shots/%s/{slug}/ has the pictures"
        steps += [
            (f"{slug}: dialogs", [*lab_command, "native", slug], shots % "native"),
            (f"{slug}: WebUI", [*lab_command, "web", slug], shots % "web"),
        ]
    failed = False
    for name, command, way_forward in steps:
        done = subprocess.run(command, cwd=lab.ROOT, capture_output=True, text=True)
        typer.echo(f"{'ok   ' if done.returncode == 0 else 'FAIL '} {name}")
        if done.returncode:
            failed = True
            typer.echo(f"{done.stdout}{done.stderr}".strip() + f"\n      To fix it: {way_forward}")
    if failed:
        raise typer.Exit(1)
    typer.echo("Ready for a pull request. Add a screenshot!")


@app.command()
def affected(
    since: Annotated[str, typer.Argument(help="A branch or commit, such as origin/main.")],
) -> None:
    """Print the themes a change can touch, as JSON: the ones it edits, or all if it is shared."""
    changed = subprocess.run(
        ["git", "diff", "--name-only", f"{since}...HEAD"],
        cwd=lab.ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    code = [Path(file) for file in changed if not file.endswith((".md", ".webp"))]
    own = {file.parts[1] for file in code if file.parts[0] == "themes"}
    shared = any(file.parts[0] != "themes" for file in code)
    typer.echo(json.dumps([slug for slug in slugs() if shared or slug in own]))


@app.command()
def down() -> None:
    """Remove every container of the lab."""
    lab.tear_down()


@app.command()
def web(
    theme: str,
    line: Annotated[list[str] | None, typer.Option(help="Default: every line")] = None,
    screen: Annotated[list[str] | None, typer.Option(help="Default: every screen")] = None,
    mode: Annotated[list[Mode] | None, typer.Option(help="Default: both")] = None,
) -> None:
    """Build a theme's WebUI, open its screens, and report everything that is wrong."""
    if unknown := set(screen or ()) - SCREENS.keys():
        raise typer.BadParameter(f"no screen called {', '.join(sorted(unknown))}")
    lab.need_swarm()
    worn = load(theme)

    def check(line: str) -> tuple[str, dict[str, list[str]]]:
        built = webui.build(worn, line, BUILT / "webui" / theme / line)
        targets = [_target(worn, each, line, built) for each in mode or MODES]
        problems = {}
        with lab.web_client(line, built) as url:
            for target in targets:
                problems |= _named(target, walk(replace(target, url=url), screen or ()))
        if not screen:
            with lab.web_client(line, built, login=True) as url:
                for target in targets:
                    problems |= _named(target, login(replace(target, url=url)))
        return line, problems

    failed = False
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for name, problems in pool.map(check, line or QBITTORRENT):
            typer.echo(f"{theme} on {name}: {'problems' if problems else 'clean'}")
            _report(problems)
            failed |= bool(problems)
    if failed:
        raise typer.Exit(1)


def _target(theme: Theme, mode: Mode, line: str, built: Path) -> Walk:
    other = f"scene-{'dark' if mode == 'light' else 'light'}.svg"
    drawings = [p for p in built.glob("public/cutie/*.svg") if p.name != other]
    painted = "".join(p.read_text(encoding="utf-8") for p in drawings)
    chosen = colours_of(theme, mode, webui.stylesheet(theme, line) + painted)
    return Walk("", line, SHOTS / "web" / theme.slug / line / mode, mode, chosen)


def _named(target: Walk, problems: dict[str, list[str]]) -> dict[str, list[str]]:
    return {f"{target.scheme} {name}": found for name, found in problems.items()}


@app.command()
def desktop(
    theme: str,
    version: Annotated[list[str] | None, typer.Option(help="Default: every version")] = None,
    mode: Annotated[list[Mode] | None, typer.Option(help="Default: both")] = None,
) -> None:
    """Photograph every window of the desktop app in a theme, and report foreign colours."""
    lab.need_swarm()
    worn = load(theme)
    failed = False
    for each in mode or MODES:
        built = desktop_theme.build(worn, each, BUILT)

        def photograph(version: str, built: Path = built, each: Mode = each) -> Run:
            out = SHOTS / "desktop" / theme / version / each
            return version, desktop_app.photograph(version, out, built, scheme=OPPOSITE[each])

        with ThreadPoolExecutor(AT_ONCE) as pool:
            failed |= _judge(worn, each, pool.map(photograph, version or desktop_app.VERSIONS))
    if failed:
        raise typer.Exit(1)


@app.command()
def native(
    theme: str,
    line: Annotated[list[str] | None, typer.Option(help="Default: the newest line")] = None,
    mode: Annotated[list[Mode] | None, typer.Option(help="Default: both")] = None,
) -> None:
    """Draw qBittorrent's dialogs in this system's own style, and report foreign colours."""
    from tests.lab import native as native_style  # Qt, which only this command needs

    worn = load(theme)
    failed = False
    for each in mode or MODES:
        bundle = desktop_theme.build(worn, each, BUILT)
        runs = [
            (
                name,
                native_style.photograph(
                    bundle, name, SHOTS / "native" / theme / name / each, OPPOSITE[each]
                ),
            )
            for name in line or [LATEST]
        ]
        failed |= _judge(worn, each, runs)
    if failed:
        raise typer.Exit(1)


def _judge(theme: Theme, mode: Mode, runs: Iterable[Run]) -> bool:
    """Whether a picture of the desktop app shows a colour the theme never chose. Says which."""
    chosen = colours_of(theme, mode, desktop_theme.files(theme, mode)["stylesheet.qss"])
    failed = False
    for name, pictures in runs:
        problems = {p.stem: found for p in pictures if (found := stray(p, chosen))}
        typer.echo(f"{theme.slug} {mode} on {name}: {len(pictures)} pictures")
        _report(problems)
        failed |= bool(problems)
    return failed


def _report(problems: dict[str, list[str]]) -> None:
    for where, lines in problems.items():
        typer.echo("\n".join([f"  {where}", *(f"    {text}" for text in lines)]))


@app.command()
def gallery(theme: Annotated[list[str] | None, typer.Argument(help="Default: all")] = None) -> None:
    """Make the README's picture of a theme: docs/<slug>.webp."""
    lab.need_swarm()
    shots = SHOTS / "gallery"
    shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for slug in theme or slugs():
            built = webui.build(load(slug), LATEST, BUILT / "webui" / slug / LATEST)
            taken = []
            for name in ("login", "main"):
                with lab.web_client(LATEST, built, login=name == "login") as url:
                    for mode in MODES:
                        page = browser.new_page(**DEVICES["desktop"], color_scheme=mode)
                        if name == "main":
                            open_app(page, url)
                        else:
                            page.goto(url, wait_until="networkidle")
                        taken.append(shots / f"{slug}-{name}-{mode}.png")
                        page.screenshot(path=taken[-1])
                        page.close()
            typer.echo(cover(taken, lab.ROOT / "docs" / f"{slug}.webp"))


if __name__ == "__main__":
    app()
