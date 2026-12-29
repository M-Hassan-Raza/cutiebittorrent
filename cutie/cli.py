"""The `cutie` command."""

import shutil
from pathlib import Path
from typing import Annotated

import typer

from cutie import desktop, sources, theme, webui

app = typer.Typer(no_args_is_help=True, add_completion=False)

Slugs = Annotated[list[str] | None, typer.Argument(help="Themes to build. Default: all.")]
Out = Annotated[Path, typer.Option(help="Output folder.")]


@app.command()
def build(slugs: Slugs = None, out: Out = theme.ROOT / "dist", line: str | None = None) -> None:
    """Build themes into OUT: <slug>.qbtheme and webui/<slug>/<qBittorrent line>/."""
    out.mkdir(parents=True, exist_ok=True)
    for slug in slugs or theme.slugs():
        spec = theme.load(slug)
        desktop.build(spec, out)
        for each in [line] if line else sources.QBITTORRENT:
            webui.build(spec, each, out / "webui" / slug / each)
        typer.echo(f"built {spec.name}")


@app.command()
def package(out: Out = theme.ROOT / "dist") -> None:
    """Zip each built WebUI for release, one archive per theme."""
    for folder in sorted((out / "webui").iterdir()):
        archive = shutil.make_archive(str(out / f"{folder.name}-webui"), "zip", folder)
        typer.echo(Path(archive).name)
