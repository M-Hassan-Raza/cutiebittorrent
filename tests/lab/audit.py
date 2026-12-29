"""Finds what a theme can break on a live page: text nobody can read, controls nobody can reach.

Contrast is measured by axe-core, the engine behind most contrast checkers.
"""

from collections.abc import Iterator
from functools import cache

from playwright.sync_api import Frame, Page

from cutie.sources import unpack

AXE = ("4.14.1", "e6b0ce02b84d892e2e33e403485e7f3d6c29e2be6df65daf44d89ba564139745")


@cache
def _script() -> str:
    version, sha256 = AXE
    url = f"https://registry.npmjs.org/axe-core/-/axe-core-{version}.tgz"
    return (unpack(url, sha256, f"axe-core-{version}") / "axe.min.js").read_text(encoding="utf-8")


def unreadable(page: Page) -> list[str]:
    """One line per element whose text misses WCAG AA contrast."""
    found = []
    for frame in _frames(page):
        if not frame.evaluate("() => typeof axe !== 'undefined'"):
            frame.evaluate(_script())
        result = frame.evaluate(
            "() => axe.run(document, {runOnly: ['color-contrast'], iframes: false})"
        )
        for violation in result["violations"]:
            for node in violation["nodes"]:
                data = node["any"][0]["data"]
                found.append(
                    f"{data['fgColor']} on {data['bgColor']} is {data['contrastRatio']}: "
                    f"{node['target'][-1]}"
                )
    return found


# A control that overflows its table cell's padding is replaced by an ellipsis, even if most of it
# would fit. It keeps its place in the layout, so nothing else gives it away.
_CUT_OFF = """() => [...document.querySelectorAll("td :is(input, select, button)")]
    .filter((control) => control.checkVisibility())
    .filter((control) => {
        const cell = control.closest("td");
        const [own, around] = [getComputedStyle(control), getComputedStyle(cell)];
        const end = control.getBoundingClientRect().right + parseFloat(own.marginRight);
        const edge = cell.getBoundingClientRect().right;
        const room = around.textOverflow === "ellipsis" ? parseFloat(around.paddingRight) : 0;
        return around.overflowX === "hidden" && end > edge - room + 0.5;
    })
    .map((control) => control.id || control.className || control.type)"""


def cut_off(page: Page) -> list[str]:
    """One line per control that its table cell hides, wholly or partly."""
    return [f"cut off: {name}" for frame in _frames(page) for name in frame.evaluate(_CUT_OFF)]


_OVERFLOWING = """() => {
    const forms = [...document.querySelectorAll(".mocha iframe")]
        .filter((frame) => frame.checkVisibility())
        .map((frame) => [frame.title || frame.id, frame.contentDocument.scrollingElement])
        .map(([name, form]) => [name, form.scrollHeight - form.clientHeight]);
    const tabs = [...document.querySelectorAll(".mocha .tab-menu")]
        .filter((menu) => menu.checkVisibility())
        .map((menu) => ["the row of tabs", menu.scrollWidth - menu.clientWidth]);
    return [...forms, ...tabs]
        .filter(([, excess]) => excess > 0)
        .map(([name, excess]) => `${name} by ${excess}px`);
}"""


def overflowing(page: Page) -> list[str]:
    """One line per dialog too small for its form or its tabs, so the last ones are out of sight."""
    return [f"does not fit: {dialog}" for dialog in page.evaluate(_OVERFLOWING)]


_SIDEWAYS = """() => {
    const own = window === top ? [] : [[document.title, document.scrollingElement]];
    const inside = [...document.querySelectorAll(".mocha .mochaContentWrapper")]
        .map((dialog) => [dialog.closest(".mocha").id, dialog]);
    return [...own, ...inside]
        .filter(([, form]) => form.checkVisibility() && form.scrollWidth > form.clientWidth + 1)
        .map(([name, form]) => `${name} by ${form.scrollWidth - form.clientWidth}px`);
}"""


def sideways(page: Page) -> list[str]:
    """One line per dialog that runs off its right edge."""
    return [f"too wide: {name}" for frame in _frames(page) for name in frame.evaluate(_SIDEWAYS)]


def _frames(page: Page) -> Iterator[Frame]:
    """The page and its dialogs, but not RSS articles: those are the feed's own pages, in a frame
    where scripts never answer."""
    for frame in page.frames:
        if frame.parent_frame and frame.frame_element().get_attribute("sandbox") is not None:
            continue
        yield frame
