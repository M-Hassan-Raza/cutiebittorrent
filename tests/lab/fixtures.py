"""Torrents for the test lab: legal, realistic names, and one in every state worth looking at.

Payloads are all zeros, so a "4 GB" file is a sparse file that takes no disk, every piece has the
same hash, and a file truncated at 62% is a torrent that is 62% done.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path

import bencode2

PIECE = 4 * 1024 * 1024
MB = 1024 * 1024
NEWEST = datetime(2026, 12, 28, 9, tzinfo=UTC)
TRACKER = "http://seeder:9000/announce"
# Nobody answers there, so qBittorrent keeps them on its list. It drops one that says 404.
MIRRORS = ("http://mirror.invalid/films/", "http://archive.invalid/pub/films/")


@dataclass(frozen=True)
class Torrent:
    name: str
    megabytes: int
    category: str
    done: int  # percent the client starts with
    seeded: bool = True  # whether the lab's seeder has it
    stopped: bool = False
    tags: str = ""
    limit_kb: int = 0  # download limit; 0 is unlimited
    files: tuple[str, ...] = ()  # names inside a multi-file torrent
    broken: bool = False  # saved somewhere unwritable, so it errors
    trackers: tuple[str, ...] = (TRACKER,)
    mirrors: tuple[str, ...] = ()  # HTTP sources

    @property
    def downloads(self) -> bool:
        """Whether it keeps downloading from the lab's seeder."""
        return self.seeded and self.done < 100 and not self.stopped and not self.broken


TORRENTS = [
    Torrent(
        "archlinux-2026.12.01-x86_64.iso", 1180, "Linux ISOs", 62, tags="weekly", limit_kb=1100
    ),
    Torrent(
        "Big Buck Bunny (2008) 4K",
        960,
        "Open movies",
        88,
        limit_kb=1200,
        files=(
            "Big Buck Bunny.mkv",
            "Subtitles/en.srt",
            "Subtitles/nl.srt",
            "Artwork/poster.png",
            "README.txt",
        ),
    ),
    Torrent("debian-13.2.0-amd64-netinst.iso", 700, "Linux ISOs", 100, tags="favourite"),
    Torrent("Elephants Dream (2006) 1080p", 820, "Open movies", 34, seeded=False),
    Torrent("Fedora-Workstation-Live-44-x86_64.iso", 2300, "Linux ISOs", 17, limit_kb=1700),
    Torrent(
        "Internet Archive - Apollo 11 Flight Audio",
        1400,
        "Archives",
        100,
        stopped=True,
        tags="favourite",
        files=("Tape 885.flac", "Tape 886.flac", "Tape 887.flac"),
    ),
    Torrent("LibreOffice_26.8.2_Linux_x86-64_deb.tar.gz", 230, "", 100),
    Torrent("linuxmint-23-cinnamon-64bit.iso", 2900, "Linux ISOs", 45, stopped=True),
    Torrent("NASA Artemis II Image Collection", 640, "Archives", 0, broken=True),
    Torrent("Project Gutenberg Top 1000 (epub)", 480, "Books", 100, tags="favourite, weekly"),
    Torrent(
        "raspios-trixie-arm64-lite.img.xz",
        510,
        "Linux ISOs",
        71,
        limit_kb=640,
        trackers=(TRACKER, "udp://tracker.invalid:1337/announce"),
    ),
    Torrent("Sintel (2010) Director's Cut", 1100, "Open movies", 100),
    Torrent("Tears of Steel (2012) 4K", 1900, "Open movies", 6, limit_kb=900, mirrors=MIRRORS),
    Torrent("ubuntu-26.10-desktop-amd64.iso", 3400, "Linux ISOs", 93, tags="weekly", limit_kb=60),
    Torrent("Wikipedia English 2026-12 (Kiwix)", 3900, "Archives", 0, seeded=False),
]


def layout(torrent: Torrent) -> list[tuple[str, int]]:
    """(path, bytes) for each file. In a multi-file torrent the last ones are small extras."""
    total = torrent.megabytes * MB
    if not torrent.files:
        return [(torrent.name, total)]
    extras = len(torrent.files) - 1
    # A film comes with small extras; anything else is split evenly.
    each = 3 * MB if torrent.files[0].endswith(".mkv") else total // len(torrent.files)
    sizes = [total - each * extras] + [each] * extras
    return [
        (f"{torrent.name}/{name}", size) for name, size in zip(torrent.files, sizes, strict=True)
    ]


def metainfo(torrent: Torrent) -> bytes:
    files = layout(torrent)
    total = sum(size for _, size in files)
    full, rest = divmod(total, PIECE)
    pieces = hashlib.sha1(bytes(PIECE)).digest() * full
    if rest:
        pieces += hashlib.sha1(bytes(rest)).digest()
    info: dict[str, object] = {"name": torrent.name, "piece length": PIECE, "pieces": pieces}
    if torrent.files:
        info["files"] = [{"length": size, "path": path.split("/")[1:]} for path, size in files]
    else:
        info["length"] = total
    return bencode2.bencode(
        {
            "announce": torrent.trackers[0],
            "announce-list": [[url] for url in torrent.trackers],
            "comment": "cutiebittorrent test lab",
            "created by": "cutiebittorrent",
            "creation date": 1798000000,
            "info": info,
            "url-list": list(torrent.mirrors),
        }
    )


def allocate(torrent: Torrent, percent: int) -> list[str]:
    """Shell commands that create the first `percent` of a torrent's data as sparse files."""
    left = sum(size for _, size in layout(torrent)) * percent // 100
    commands = []
    for path, size in layout(torrent):
        have = min(left, size)
        left -= have
        if have:
            commands.append(f'mkdir -p "$(dirname "$1/{path}")" && truncate -s {have} "$1/{path}"')
    return commands


FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Linux ISO releases</title><link>http://feeds/</link>
<description>New images</description>{items}</channel></rss>"""


def write(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for index, torrent in enumerate(TORRENTS):
        (out / f"{index:02}.torrent").write_bytes(metainfo(torrent))
    seeded = [c for t in TORRENTS if t.seeded for c in allocate(t, 100)]
    client = [c for t in TORRENTS for c in allocate(t, t.done)]
    (out / "seeder.sh").write_text("\n".join(seeded), encoding="utf-8", newline="\n")
    unseen = Torrent("A torrent nobody has yet", 300, "", 0)
    (out / "new.torrent").write_bytes(metainfo(unseen))
    (out / "client.sh").write_text("\n".join(client), encoding="utf-8", newline="\n")
    items = "".join(
        f"<item><title>{t.name.replace('&', '&amp;')}</title><guid>{i}</guid>"
        f"<pubDate>{format_datetime(NEWEST - timedelta(days=i))}</pubDate>"
        f"<description>&lt;h3&gt;{t.name}&lt;/h3&gt;&lt;p&gt;Fresh build, {t.megabytes} MB. "
        f'&lt;a href="http://feeds/"&gt;Release notes&lt;/a&gt;&lt;/p&gt;</description>'
        f'<enclosure url="http://feeds/{i:02}.torrent" type="application/x-bittorrent"/></item>'
        for i, t in enumerate(TORRENTS)
    )
    (out / "feed.xml").write_text(FEED.format(items=items), encoding="utf-8")
    (out / "labsearch.py").write_text(SEARCH_PLUGIN, encoding="utf-8")


SEARCH_PLUGIN = """# VERSION: 1.00
# AUTHORS: cutiebittorrent
from novaprinter import prettyPrinter


class labsearch:
    url = "http://feeds"
    name = "Lab index"
    supported_categories = {"all": "0", "software": "1", "movies": "2"}

    def search(self, what, cat="all"):
        names = ["ubuntu-26.10-desktop-amd64.iso", "ubuntu-26.10-live-server-amd64.iso",
                 "kubuntu-26.10-desktop-amd64.iso", "xubuntu-26.04.1-minimal-amd64.iso",
                 "ubuntu-24.04.4-desktop-amd64.iso", "lubuntu-26.10-desktop-amd64.iso"]
        for i, name in enumerate(names):
            prettyPrinter({"link": f"http://feeds/{i:02}.torrent", "name": name,
                           "size": str((3400 - 310 * i) * 1024 * 1024),
                           "seeds": str(4210 // (i + 1)),
                           "leech": str(180 // (i + 1)), "engine_url": self.url,
                           "desc_link": self.url, "pub_date": 1797000000 - i * 864000})
"""
