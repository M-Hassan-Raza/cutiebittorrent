"""The few edits made to upstream's own WebUI files, for what a stylesheet can't reach.

Every pattern must match. If upstream moves one, the build fails instead of shipping a WebUI that
is half themed.
"""

import re
from hashlib import sha256
from pathlib import Path

from cutie.theme import Theme

SKIN = "cutie/skin.css"
CANVAS_ERA = ("5.0", "5.1")  # lines whose dialogs are drawn on a canvas by default


def _painted(name: str) -> str:
    """Script that reads one of the skin's colours, for a canvas, which knows no CSS."""
    return f'getComputedStyle(document.documentElement).getPropertyValue("--{name}")'


def colour_scripts(line: str, private: Path) -> None:
    """Hand the colours written into scripts over to the theme."""
    styles = "this.vals" if line in CANVAS_ERA else "this._styles"
    edits = {
        "scripts/dynamicTable.js": [("#e60", "var(--accent)"), ("#C1D5E7", "var(--select)")],
        "rename_files.html": [("#CC0033", "var(--error)")],
        "scripts/piecesbar.js": [
            (f"fillStyle = {styles}.downloadingColor", f"fillStyle = {_painted('accent2')}"),
            (f"fillStyle = {styles}.haveColor", f"fillStyle = {_painted('progress')}"),
        ],
    }
    if line in CANVAS_ERA:
        # The options later lines set themselves: plain elements, which CSS can style.
        edits["scripts/lib/mocha.min.js"] = [
            ("useCanvas:true,useCanvasControls:true", "useCanvas:false,useCanvasControls:false"),
            ("shadowBlur:5,shadowOffset:{x:0,y:1}", "shadowBlur:0,shadowOffset:{x:0,y:0}"),
        ]
    else:
        edits["scripts/piecesbar.js"].append(
            (
                "hsl(${hue}, ${saturation}%, ${lightness}%)",
                f"color-mix(in srgb, ${{{_painted('progress')}}} ${{normalizedValue * 100}}%, "
                f"${{{_painted('line')}}})",
            )
        )
    for name, replacements in edits.items():
        path = private / name
        text = path.read_text(encoding="utf-8")
        for old, new in replacements:
            if old not in text:
                raise RuntimeError(f"{line} {name}: upstream no longer contains {old}")
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")


def follow_mode(line: str, private: Path) -> None:
    """Give the windows and frames that upstream forgot the mode of the page that opened them."""
    script = (
        '<script>document.documentElement.classList.toggle("dark", '
        'window.parent.document.documentElement.classList.contains("dark"));</script>'
    )
    for page in private.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "color-scheme.js" not in text:
            page.write_text(text.replace("</head>", f"{script}</head>", 1), encoding="utf-8")
    if line in CANVAS_ERA:
        # RSS articles open in a frame that runs no scripts. Later lines pass it the mode like this.
        rss = private / "views" / "rss.html"
        text, found = re.subn(
            r"(srcdoc = (['`])<html)(?=><head>)",
            r'\1 class="\2 + document.documentElement.className + \2"',
            rss.read_text(encoding="utf-8"),
        )
        if found != 1:
            raise RuntimeError(f"{line} rss.html: upstream no longer builds its frame the same way")
        rss.write_text(text, encoding="utf-8")


def absorb_late_stylesheets(private: Path) -> str:
    """Take over the stylesheets that scripts load again later, and return what was in them.

    Opening Options reloads the tab styles after the skin, which would undo part of it. The skin
    starts with their rules instead, and the files stay behind empty.
    """
    absorbed = []
    for name in ("Tabs.css", "vanillaSelectBox.css"):
        path = private / "css" / name
        text = path.read_text(encoding="utf-8")
        # 5.0 imports its colours in every file; the main page has them already.
        absorbed.append(re.sub(r"^@import .*$", "", text, flags=re.MULTILINE).strip())
        path.write_text("/* These rules are part of cutie/skin.css. */\n", encoding="utf-8")
    return "\n\n".join(absorbed)


def link_skin(theme: Theme, out: Path) -> None:
    """Load the skin last on the main page, the login page and every dialog that is its own page."""
    # The theme's name is part of the address, so switching themes never shows a cached skin.
    link = f'<link rel="stylesheet" href="{SKIN}?v=${{CACHEID}}-{theme.slug}">'
    for page in out.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "</head>" in text:
            # On one line: in 5.0 one of these sits inside a JavaScript string.
            page.write_text(text.replace("</head>", f"{link}</head>", 1), encoding="utf-8")


def replace_gifs(private: Path, drawn: dict[str, str]) -> None:
    """Swap the GIF artwork of older lines for the theme's SVGs, wherever it is referenced."""
    images = private / "images"
    names = sorted({gif.stem for gif in images.glob("*.gif")} & drawn.keys())
    if not names:
        return
    for name in names:
        (images / f"{name}.gif").unlink()
        (images / f"{name}.svg").write_text(drawn[name], encoding="utf-8")
    reference = re.compile(rf"(images/(?:{'|'.join(names)}))\.gif")
    for path in private.rglob("*"):
        if path.suffix in (".css", ".js", ".html"):
            text = path.read_text(encoding="utf-8")
            if reference.search(text):
                path.write_text(reference.sub(r"\1.svg", text), encoding="utf-8")


def stamp_images(out: Path) -> None:
    """Make every image's address depend on what is in it.

    Browsers keep images for a week, so after a change of theme they would show the old icons.
    """

    def stamp(reference: re.Match[str]) -> str:
        for part in ("private", "public"):
            image = out / part / reference[0]
            if image.exists():
                return f"{reference[0]}?{sha256(image.read_bytes()).hexdigest()[:8]}"
        return reference[0]

    for path in out.rglob("*"):
        if path.suffix in (".css", ".js", ".html"):
            text = path.read_text(encoding="utf-8")
            path.write_text(re.sub(r"images/[\w-]+\.svg", stamp, text), encoding="utf-8")
