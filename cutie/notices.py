"""Licence notices for the third-party work inside a build."""

from cutie import sources
from cutie.theme import ROOT, Theme


def text(theme: Theme, *, fonts: bool = False, qbittorrent: str | None = None) -> str:
    parts = [
        ("cutiebittorrent", (ROOT / "LICENSE").read_text(encoding="utf-8")),
        ("Phosphor Icons", (sources.phosphor() / "LICENSE").read_text(encoding="utf-8")),
    ]
    if theme.credit:
        parts.append(("Palette", theme.credit))
    if fonts:
        parts += [
            (f.family, (sources.font(f) / "LICENSE").read_text(encoding="utf-8"))
            for f in theme.fonts
        ]
    if qbittorrent:
        parts.append(
            (
                "qBittorrent WebUI",
                f"The files in public/ and private/ come from qBittorrent {qbittorrent} and were "
                "changed by cutiebittorrent (stylesheet, icons, fonts and a few colours in "
                "scripts).\nThey are licensed under the GPL, version 2 or later, except files "
                "that carry their own notice; the full text is in COPYING.GPLv2.\n"
                "Source: https://github.com/qbittorrent/qBittorrent/tree/"
                f"release-{qbittorrent}/src/webui/www",
            )
        )
    return "\n\n".join(f"{title}\n{'=' * len(title)}\n\n{body.strip()}" for title, body in parts)
