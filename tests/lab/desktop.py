"""Photographs the real desktop app wearing a theme. Needs the swarm from `lab.start_swarm`."""

import shutil
from pathlib import Path

from tests.lab import lab

# Every version we test, and the Linux release that ships it.
VERSIONS = {
    "4.6.4": "alpine:3.20",
    "5.0.2": "alpine:3.21",
    "5.1.4": "alpine:3.23",
    "5.2.1": "alpine:3.24",
    "5.3.2": "debian:sid",
}
RECIPES = lab.ROOT / "tests" / "desktop"
# What the probe has to have found in every version. It walks more, but this must never go missing.
REQUIRED = {
    *(f"details-{tab}" for tab in ("general", "trackers", "peers", "http-sources", "content")),
    *(f"dialog-about-{tab}" for tab in ("about", "authors", "license", "software-used")),
    *(
        f"dialog-options-{page}"
        for page in (
            "behavior",
            "downloads",
            "connection",
            "speed",
            "bittorrent",
            "rss",
            "advanced",
        )
    ),
    *(
        f"dialog-{name}"
        for name in (
            *("add-category", "add-peers", "add-tag", "add-torrent", "add-trackers"),
            *("createtorrent", "downloadfromurl", "edit-trackers", "global-limits"),
            *("managecookies", "new-subscription", "preview-file", "remove", "rename"),
            *("rss-downloader", "search-plugins", "statistics", "torrent-options"),
        )
    ),
    *("main", "main-unfocused", "menu-torrent", "menu-columns", "combo-toolbar"),
    *("tab-execution-log", "tab-search", "tab-search-results"),
}


def _image(version: str) -> str:
    """An image with that version of the app, built the first time it is needed."""
    image = f"cutie-desktop:{version}"
    if not lab.docker("images", "-q", image):
        system, _, release = VERSIONS[version].partition(":")
        recipe = str(RECIPES / f"Dockerfile.{system}")
        tag = ("-t", image, "--build-arg", f"RELEASE={release}")
        lab.docker("build", *tag, "-f", recipe, str(RECIPES))
    return image


def photograph(
    version: str, out: Path, theme: Path | None = None, *, scheme: str = "light", limit: int = 400
) -> list[Path]:
    """Every window, menu and dialog of one version. Without a theme, its stock look."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    name = f"desktop-{version}-{theme.stem if theme else 'stock'}"
    lab.remove(name)
    lab.start(
        name,
        *("--init", "-p", "127.0.0.1::8080"),
        *("-v", f"{out.resolve()}:/out", "-v", f"{lab.FIXTURES}:/fixtures:ro"),
        *("-v", f"{lab.ROOT}/tests/desktop:/probe:ro", "-e", f"SCHEME={scheme.title()}"),
        *(
            ("-v", f"{theme.resolve()}:/theme.qbtheme:ro", "-e", "THEME=/theme.qbtheme")
            if theme
            else ()
        ),
        *("--entrypoint", "sh", _image(version)),
        *("-c", "mkdir -p /data && sh /fixtures/client.sh /data && exec sh /probe/run.sh"),
    )
    try:
        client = lab.connect(name)
        lab.until(lambda: client.app.version, f"{name} did not start")
        if client.app.version != f"v{version}":
            raise RuntimeError(
                f"{VERSIONS[version]} now ships {client.app.version}: update VERSIONS in {__file__}"
            )
        lab.populate(client)
        (out / "go").touch()
        lab.until((out / "done").exists, f"{name} never finished its walk", limit)
    finally:
        log = lab.docker("logs", f"{lab.PREFIX}{name}", check=False)
        (out / "container.log").write_text(log, encoding="utf-8")
        lab.remove(name)
    pictures = sorted(out.glob("*.png"))
    if missing := REQUIRED - {picture.stem for picture in pictures}:
        raise RuntimeError(f"{version} never showed {', '.join(sorted(missing))}")
    return pictures
