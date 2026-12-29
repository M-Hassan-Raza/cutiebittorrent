"""The `cutie` command."""

import re
import shutil
from pathlib import Path
from typing import Annotated

import typer

from cutie import desktop, release, sources, theme, webui

app = typer.Typer(no_args_is_help=True, add_completion=False)

Slugs = Annotated[list[str] | None, typer.Argument(help="Themes to build. Default: all.")]
Out = Annotated[Path, typer.Option(help="Output folder.")]


@app.command()
def build(slugs: Slugs = None, out: Out = theme.ROOT / "dist", line: str | None = None) -> None:
    """Build themes into OUT: <slug>-<mode>.qbtheme and webui/<slug>/<qBittorrent line>/."""
    for slug in slugs or theme.slugs():
        spec = theme.load(slug)
        for mode in theme.MODES:
            desktop.build(spec, mode, out)
        for each in [line] if line else sources.QBITTORRENT:
            webui.build(spec, each, out / "webui" / slug / each)
        typer.echo(f"built {spec.name}")


@app.command()
def new(
    slug: Annotated[str, typer.Argument(help="Lowercase, with dashes, such as night-shift.")],
    like: Annotated[str, typer.Option(help="The theme to start from.")] = "mochi",
) -> None:
    """Start a new theme as a copy of another one."""
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        raise typer.BadParameter("use lowercase letters, digits and dashes, such as night-shift")
    folder = theme.THEMES / slug
    if folder.exists():
        raise typer.BadParameter(f"{slug} exists already")
    shutil.copytree(theme.THEMES / like, folder)
    settings = folder / "theme.toml"
    name = slug.replace("-", " ").title()
    text = settings.read_text(encoding="utf-8")
    settings.write_text(
        re.sub(r'^name = ".*"$', f'name = "{name}"', text, count=1, flags=re.MULTILINE),
        encoding="utf-8",
    )
    typer.echo(
        f"{name} is in themes/{slug}. Change the colours in theme.toml, and see it with:\n"
        f"  uv run python -m tests.lab try {slug}"
    )


@app.command()
def package(out: Out = theme.ROOT / "dist") -> None:
    """Turn a finished build into the files of a release: some per theme, and one zip per app."""
    for download in release.package(out):
        typer.echo(f"{download.name}  {download.stat().st_size / 1e6:.1f} MB")


@app.command()
def notes(version: Annotated[str, typer.Argument(help="Such as 1.2.0.")]) -> None:
    """Print the notes of a release: its downloads, then what the changelog says."""
    typer.echo(release.notes(version))


@app.command()
def readme() -> None:
    """Put every theme in the README's gallery."""
    page = theme.ROOT / "README.md"
    page.write_text(release.gallery(page.read_text(encoding="utf-8")), encoding="utf-8")
