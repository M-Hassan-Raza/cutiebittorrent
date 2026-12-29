"""Pinned third-party downloads. A build pulls in only these and the fonts a theme names."""

from functools import cache
from pathlib import Path
from typing import NamedTuple

import pooch

from cutie.theme import Font

CACHE = pooch.os_cache("cutiebittorrent")
pooch.get_logger().setLevel("WARNING")


class Release(NamedTuple):
    version: str
    sha256: str
    image: str  # the tag of the official Docker image the lab tests it on


# Every release line we support, oldest first: the builder, the lab and CI all read this list. Each
# line gets a WebUI of its own, because its scripts must match the server's API.
QBITTORRENT = {
    "5.0": Release(
        "5.0.5", "79b030565fa392a6bc267b24f538d7b8e762f607ee734b3d459b19c61c168b73", "5.0.5-1"
    ),
    "5.1": Release(
        "5.1.4", "ab37deeb364049a308127c572f139bd5eb0535fa355db8821e5aa31990b5625e", "5.1.4-2"
    ),
    "5.2": Release(
        "5.2.4", "226a6ad1aa7810fcbfa58b0d28b14feb8e207726cbe774d4d267ce769c19dd6c", "5.2.4-1"
    ),
    "5.3": Release(
        "5.3.2", "11ea87efc3fb11d462a02310e0d950450ea7c461989a445b27b357b3b1dceaa5", "5.3.2-1"
    ),
}
LATEST = list(QBITTORRENT)[-1]
PHOSPHOR = ("2.1.1", "313332be6190b724da24107addd781799b48bf76b13963f24501112ffe1baadd")


def unpack(url: str, sha256: str, name: str) -> Path:
    """Download an archive once, verify it, and return the folder inside it."""
    members = pooch.retrieve(
        url,
        f"sha256:{sha256}",
        path=CACHE,
        fname=f"{name}.tgz",
        processor=pooch.Untar(extract_dir=name),
    )
    root = Path(CACHE) / name
    return root / Path(members[0]).relative_to(root).parts[0]


@cache
def qbittorrent(line: str) -> tuple[str, Path]:
    version, sha256, _ = QBITTORRENT[line]
    url = f"https://github.com/qbittorrent/qBittorrent/archive/refs/tags/release-{version}.tar.gz"
    return version, unpack(url, sha256, f"qbittorrent-{version}")


@cache
def phosphor() -> Path:
    version, sha256 = PHOSPHOR
    url = f"https://registry.npmjs.org/@phosphor-icons/core/-/core-{version}.tgz"
    return unpack(url, sha256, f"phosphor-{version}")


@cache
def font(spec: Font) -> Path:
    name = spec.package.split("/")[-1]
    url = f"https://registry.npmjs.org/{spec.package}/-/{name}-{spec.version}.tgz"
    return unpack(url, spec.sha256, f"{spec.package.strip('@').replace('/', '-')}-{spec.version}")
