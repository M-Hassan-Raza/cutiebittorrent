"""Walks the WebUI screens of a running lab client, saving pictures and collecting problems."""

import multiprocessing
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

from tests.lab.audit import cut_off, overflowing, unreadable
from tests.lab.stray import stray
from tests.lab.webui_screens import DEVICES, SCREENS, open_app

WORKERS = 2
TIME_LIMIT = 480  # seconds, for a whole walk
# Requests that fail in stock qBittorrent too.
UPSTREAM = (
    "hash=undefined",  # after a right click on a column heading
    "getFreeSpaceAtPath",  # 5.2 asks for it, but only 5.3 has it: qBittorrent issue 24989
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
        if screen.since <= target.line <= screen.until and (not only or name in only)
    ]
    shares = [names[i::WORKERS] for i in range(WORKERS)]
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


def _visit(browser: Browser, target: Walk, name: str) -> list[str]:
    """Open one screen in a fresh page, so no screen inherits another's leftovers."""
    screen = SCREENS[name]
    page = _open(browser, target, screen.device)
    page.set_default_timeout(20_000)
    problems: set[str] = set()
    page.on("pageerror", lambda error: problems.add(f"script error: {error}"))
    page.on(
        "response",
        lambda r: (
            r.status >= 400
            and not any(known in r.url for known in UPSTREAM)
            and problems.add(f"{r.status} {r.url}")
        ),
    )
    try:
        open_app(page, target.url)
        screen.show(page)
        picture = target.out / f"{name}.png"
        page.screenshot(path=picture)
        problems.update(unreadable(page) + cut_off(page) + stray(picture, target.colours))
        fits = target.line >= screen.fits_since
        if fits and screen.device not in ("tablet", "phone"):  # where every dialog scrolls
            problems.update(overflowing(page))
    except Exception as error:  # one broken screen must not hide the rest
        page.screenshot(path=target.out / f"{name}.png")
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
            page.goto(target.url)
            page.wait_for_load_state("networkidle")
            page.screenshot(path=target.out / f"{name}.png")
            page.locator("#username").fill("admin")
            page.locator("#password").fill("not the password")
            page.locator("#loginButton").click()
            page.wait_for_function("() => document.getElementById('error_msg').textContent !== ''")
            refused = target.out / f"{name}-refused.png"
            page.screenshot(path=refused)
            if found := unreadable(page) + stray(refused, target.colours):
                problems[name] = found
    return problems
