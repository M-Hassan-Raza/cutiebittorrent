"""Walks the WebUI screens of a running lab client, saving pictures and collecting problems."""

import multiprocessing
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Browser, Page, Response, sync_playwright

from cutie.sources import QBITTORRENT
from tests.lab.audit import axe, cut_off, overflowing, sideways, unreadable
from tests.lab.stray import shades, stray
from tests.lab.webui_screens import DEVICES, SCREENS, open_app

WORKERS = 4  # screens mostly wait for animations, so these share two cores well
TIME_LIMIT = 480  # seconds, for a whole walk
# Requests and scripts that are meant to fail, or fail in stock qBittorrent too, and in which lines.
REFUSED = (
    ("auth/login", tuple(QBITTORRENT)),  # the wrong password on purpose
    ("hash=undefined", tuple(QBITTORRENT)),  # after a right click on a column heading
    ("getFreeSpaceAtPath", ("5.2",)),  # asked for a release too early: qBittorrent issue 24989
    ("reading 'nodeName'", ("5.0",)),  # a right click beside the RSS feeds; fixed in 5.1
)


@dataclass(frozen=True)
class Walk:
    url: str
    line: str  # the client's release line, such as "5.3"
    out: Path
    scheme: str  # what the browser says the system prefers: "light" or "dark"
    colours: frozenset[tuple[int, int, int]]  # everything the theme may paint with


def walk(target: Walk, only: Sequence[str] = ()) -> dict[str, list[str]]:
    """Problems by screen: text, controls and colours that are wrong, and whatever failed."""
    target.out.mkdir(parents=True, exist_ok=True)
    names = [
        name
        for name, screen in SCREENS.items()
        if screen.exists_in(target.line) and (not only or name in only)
    ]
    if not names:
        return {"nothing": [f"{target.line} has none of the screens asked for"]}
    shares = [names[i::WORKERS] for i in range(WORKERS)]
    axe()  # downloaded here, or the workers would read it while another is still unpacking it
    # A worker per browser, killed at the limit: one stuck page must not stall the whole run.
    with multiprocessing.Pool(WORKERS) as pool:
        parts = pool.starmap_async(_walk_some, [(target, share) for share in shares])
        found = {
            name: problems for part in parts.get(TIME_LIMIT) for name, problems in part.items()
        }
    return {name: found[name] for name in names if found.get(name)}


def _walk_some(target: Walk, names: Sequence[str]) -> dict[str, list[str]]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        return {name: _visit(browser, target, name) for name in names}


def _open(browser: Browser, target: Walk, device: str) -> Page:
    return browser.new_page(device_scale_factor=2, color_scheme=target.scheme, **DEVICES[device])


def _photograph(page: Page, picture: Path) -> None:
    page.screenshot(path=picture, animations="disabled")  # as they look once they have ended


def _listen(page: Page, line: str) -> set[str]:
    """Fills with the scripts and requests that fail from now on."""
    page.set_default_timeout(20_000)
    problems: set[str] = set()
    refused = [text for text, lines in REFUSED if line in lines]

    def failed(problem: str) -> None:
        if not any(text in problem for text in refused):
            problems.add(problem)

    def answered(response: Response) -> None:
        if response.status >= 400:
            failed(f"{response.status} {response.url}")

    page.on("pageerror", lambda error: failed(f"script error: {error}"))
    page.on("response", answered)
    return problems


def _visit(browser: Browser, target: Walk, name: str) -> list[str]:
    """Open one screen in a fresh page, so no screen inherits another's leftovers."""
    screen = SCREENS[name]
    page = _open(browser, target, screen.device)
    problems = _listen(page, target.line)
    try:
        open_app(page, target.url)
        screen.show(page)
        picture = target.out / f"{name}.png"
        _photograph(page, picture)
        problems.update(unreadable(page) + cut_off(page) + stray(picture, target.colours))
        fits = target.line >= screen.fits_since
        if fits and screen.device not in ("tablet", "phone"):  # where every dialog scrolls
            problems.update(overflowing(page))
        if screen.device == "phone":
            problems.update(sideways(page))
    except Exception as error:  # one broken screen must not hide the rest
        _photograph(page, target.out / f"{name}.png")
        problems.add(f"could not open: {str(error).splitlines()[0]}")
    finally:
        page.close()
    return sorted(problems)


def login(target: Walk) -> dict[str, list[str]]:
    """The same for the login page: fresh, after a wrong password, on every device."""
    problems = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for device in DEVICES:
            name = f"login-{device}"
            page = _open(browser, target, device)
            # The scene blends its colours, so what it looks like on its own is allowed too.
            scene = target.out / f"{name}-scene.png"
            page.goto(f"{target.url}/cutie/scene-{target.scheme}.svg")
            _photograph(page, scene)
            colours = target.colours | shades(scene)
            found = _listen(page, target.line)
            page.goto(target.url)
            page.wait_for_load_state("networkidle")
            fresh = target.out / f"{name}.png"
            _photograph(page, fresh)
            found.update(unreadable(page) + stray(fresh, colours))
            page.locator("#username").fill("admin")
            page.locator("#password").fill("not the password")
            page.locator("#loginButton").click()
            page.wait_for_function("() => document.getElementById('error_msg').textContent !== ''")
            refused = target.out / f"{name}-refused.png"
            _photograph(page, refused)
            found.update(unreadable(page) + stray(refused, colours))
            if found:
                problems[name] = sorted(found)
    return problems
