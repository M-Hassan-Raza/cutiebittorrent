"""The test lab: a private swarm in containers, and qBittorrent clients of any version on it.

Nothing here touches a real qBittorrent. Set DOCKER_CONTEXT to choose where containers run.
"""

import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import qbittorrentapi

from cutie.sources import LATEST, QBITTORRENT
from tests.lab import fixtures

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "shots" / "fixtures"
PREFIX = "cutie-lab-"  # on every container, so the lab never touches anyone else's
NETWORK = f"{PREFIX}network"
NOX = "qbittorrentofficial/qbittorrent-nox"

CONFIG = """[LegalNotice]
Accepted=true

[BitTorrent]
Session\\DHTEnabled=false
Session\\LSDEnabled=false
Session\\PeXEnabled=false
Session\\Port=6881
Session\\DefaultSavePath=/data
Session\\QueueingSystemEnabled=true
Session\\MaxActiveDownloads=9
Session\\MaxActiveTorrents=30
Session\\MaxActiveUploads=20
Session\\MultiConnectionsPerIp=true

[Preferences]
WebUI\\LocalHostAuth=false
WebUI\\AuthSubnetWhitelistEnabled={open}
WebUI\\AuthSubnetWhitelist=0.0.0.0/0
WebUI\\HostHeaderValidation=false
WebUI\\CSRFProtection=false
Advanced\\trackerEnabled={tracker}
WebUI\\AlternativeUIEnabled={themed}
WebUI\\RootFolder=/webui
"""


def docker(*args: str, check: bool = True) -> str:
    return subprocess.run(
        ["docker", *args], check=check, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    ).stdout.strip()


def until(ready: Callable[[], object], what: str, seconds: float = 60) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if ready():
                return
        except (qbittorrentapi.APIConnectionError, qbittorrentapi.HTTPError, OSError):
            pass
        time.sleep(0.4)
    raise TimeoutError(what)


def start(name: str, *args: str) -> None:
    """Run a container of the lab. Its name marks it as ours, for when `down` removes it."""
    network = ("--network", NETWORK, "--network-alias", name)
    docker("run", "-d", "--name", f"{PREFIX}{name}", *network, *args)


def remove(name: str) -> None:
    """Let it say goodbye first: the seeder turns away a new client at a dead one's address."""
    docker("stop", "-t", "10", f"{PREFIX}{name}", check=False)
    docker("rm", "-f", "-v", f"{PREFIX}{name}", check=False)


def connect(name: str) -> qbittorrentapi.Client:
    address = docker("port", f"{PREFIX}{name}", "8080").splitlines()[0]
    return qbittorrentapi.Client(host=f"http://{address}")


def nox(
    name: str,
    line: str,
    script: str,
    *,
    tracker: bool = False,
    mounts: tuple[str, ...] = (),
    login: bool = False,
    themed: bool = False,
) -> qbittorrentapi.Client:
    """Start a headless client whose /data already holds what `script` allocates."""
    config = CONFIG.format(
        tracker=str(tracker).lower(), open=str(not login).lower(), themed=str(themed).lower()
    )
    start(
        name,
        "-p",
        "127.0.0.1::8080",
        "-e",
        "QBT_LEGAL_NOTICE=confirm",
        "-e",
        "QBT_WEBUI_PORT=8080",
        "-e",
        f"LAB_CONFIG={config}",
        "-v",
        f"{FIXTURES}:/fixtures:ro",
        *(a for m in mounts for a in ("-v", m)),
        "--entrypoint",
        "sh",
        f"{NOX}:{QBITTORRENT[line].image}",
        "-c",
        "mkdir -p /config/qBittorrent/config /data "
        '&& echo "$LAB_CONFIG" > /config/qBittorrent/config/qBittorrent.conf '
        f"&& sh /fixtures/{script} /data && chmod -R 777 /data /config && exec /entrypoint.sh",
    )
    client = connect(name)
    if login:
        until(lambda: "loginform" in urlopen(client.host).read().decode(), f"{name} has no login")
    else:
        until(lambda: client.app.version, f"{name} did not start")
    return client


def need_swarm() -> None:
    """Start the swarm unless it is up already."""
    try:
        docker("version")
    except (FileNotFoundError, subprocess.CalledProcessError):
        raise SystemExit(
            "The lab needs Docker, and it is not answering.\n"
            "Start Docker Desktop (or colima, or the docker service) and run this again.\n"
            "No Docker? See https://docs.docker.com/get-started/get-docker/"
        ) from None
    fixtures.write(FIXTURES)  # every client reads them, also when the swarm is up already
    running = docker("ps", "--format", "{{.Names}}", "--filter", f"network={NETWORK}").split()
    if not {f"{PREFIX}seeder", f"{PREFIX}feeds"} <= set(running):
        start_swarm()


def start_swarm() -> None:
    """The seeder (which is also the tracker) and a web server for the RSS feed."""
    docker("network", "create", NETWORK, check=False)
    for name in ("feeds", "seeder"):
        remove(name)
    start(
        "feeds",
        "-v",
        f"{FIXTURES}:/www:ro",
        "alpine:3.23",
        "sh",
        "-c",
        "busybox-extras httpd -f -p 80 -h /www || "
        "(apk add -q busybox-extras && busybox-extras httpd -f -p 80 -h /www)",
    )
    seeder = nox("seeder", LATEST, "seeder.sh", tracker=True)
    for index, torrent in enumerate(fixtures.TORRENTS):
        if torrent.seeded:
            add(seeder, index, is_skip_checking=True)


def add(client: qbittorrentapi.Client, index: int, **options: object) -> None:
    client.torrents_add(torrent_files=(FIXTURES / f"{index:02}.torrent").read_bytes(), **options)


def populate(client: qbittorrentapi.Client) -> None:
    """Give a client the whole collection, connected to the seeder."""
    where = "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}"
    address = docker("inspect", "-f", where, f"{PREFIX}seeder")
    for category in {t.category for t in fixtures.TORRENTS if t.category}:
        client.torrents_create_category(name=category)
    for index, torrent in enumerate(fixtures.TORRENTS):
        add(
            client,
            index,
            category=torrent.category,
            tags=torrent.tags,
            download_limit=torrent.limit_kb * 1024,
            save_path="/proc/denied" if torrent.broken else "/data",
        )

    def checked() -> bool:
        torrents = client.torrents_info()
        return len(torrents) == len(fixtures.TORRENTS) and not any(
            "checking" in t.state.lower() or t.state == "allocating" for t in torrents
        )

    until(checked, "torrents never finished checking", 90)
    hashes = {t.name: t.hash for t in client.torrents_info()}
    client.torrents_stop([hashes[t.name] for t in fixtures.TORRENTS if t.stopped])
    seeded = {t.name for t in fixtures.TORRENTS if t.downloads}

    def connected() -> bool:
        # Both sides may dial at once and hang up on each other, and then wait a minute.
        alone = [t.hash for t in client.torrents_info() if t.name in seeded and not t.num_seeds]
        if alone:
            client.torrents_add_peers(peers=[f"{address}:6881"], torrent_hashes=alone)
        return not alone

    until(connected, "torrents never found the seeder", 90)
    client.app_set_preferences(
        {"rss_processing_enabled": True, "rss_auto_downloading_enabled": True}
    )
    client.rss_add_feed(url="http://feeds/feed.xml", item_path="Linux ISO releases")
    client.search_install_plugin(sources="http://feeds/labsearch.py")
    client.rss_set_rule(
        rule_name="Weekly Arch image",
        rule_def={
            "enabled": True,
            "mustContain": "archlinux",
            "useRegex": False,
            "assignedCategory": "Linux ISOs",
            "affectedFeeds": [],
        },
    )


def tear_down() -> None:
    names = docker("ps", "-aq", "--filter", f"network={NETWORK}", "--filter", f"name=^{PREFIX}")
    if names:
        docker("rm", "-f", "-v", *names.split())
    docker("network", "rm", NETWORK, check=False)


@contextmanager
def web_client(line: str, webui: Path, *, login: bool = False) -> Iterator[str]:
    """The address of a headless client wearing a built WebUI folder.

    It is filled with torrents, or with `login`, empty and asking for a password. It goes away with
    everything it downloaded, so runs start equal and leave nothing behind. The name is never
    reused: a cancelled run cleans up late, and must not take a newer client along.
    """
    name = f"web-{line}-{webui.parent.name}-{uuid4().hex[:8]}"
    try:
        client = nox(
            name,
            line,
            "client.sh",
            mounts=(f"{webui}:/webui:ro",),
            login=login,
            themed=True,
        )
        if not login:
            populate(client)
        yield client.host
    finally:
        remove(name)
