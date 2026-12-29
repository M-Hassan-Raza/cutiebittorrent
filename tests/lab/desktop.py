"""Photographs the real desktop app wearing a theme. Needs the swarm from `lab.start_swarm`."""

import shutil
from pathlib import Path

import qbittorrentapi

from tests.lab import lab

IMAGE = "cutie-desktop"
VERSIONS = ("4.6.4", "5.0.2", "5.1.4", "5.2.1", "5.3.2")


def photograph(
    version: str, out: Path, theme: Path | None = None, *, scheme: str = "light", limit: int = 400
) -> list[Path]:
    """Every window, menu and dialog of one version. Without a theme, its stock look."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    name = f"desktop-{version}-{theme.stem if theme else 'stock'}"
    lab.docker("rm", "-f", name, check=False)
    lab.docker(
        *("run", "-d", "--init", "--name", name, "--network", lab.NETWORK, "-p", "127.0.0.1::8080"),
        *("-v", f"{out.resolve()}:/out", "-v", f"{lab.FIXTURES}:/fixtures:ro"),
        *("-v", f"{lab.ROOT}/tests/desktop:/probe:ro", "-e", f"SCHEME={scheme.title()}"),
        *(
            ("-v", f"{theme.resolve()}:/theme.qbtheme:ro", "-e", "THEME=/theme.qbtheme")
            if theme
            else ()
        ),
        *("--entrypoint", "sh", f"{IMAGE}:{version}"),
        *("-c", "mkdir -p /data && sh /fixtures/client.sh /data && exec sh /probe/run.sh"),
    )
    try:
        port = lab.docker("port", name, "8080").rsplit(":", 1)[1]
        client = qbittorrentapi.Client(host=f"http://127.0.0.1:{port}")
        lab.until(lambda: client.app.version, f"{name} did not start")
        lab.populate(client)
        (out / "go").touch()
        lab.until((out / "done").exists, f"{name} never finished its walk", limit)
    finally:
        (out / "container.log").write_text(lab.docker("logs", name, check=False), encoding="utf-8")
        lab.docker("rm", "-f", name, check=False)
    return sorted(out.glob("*.png"))
