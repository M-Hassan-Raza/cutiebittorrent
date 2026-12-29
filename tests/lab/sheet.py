"""One picture per theme for the README: the login page and the main window, by day and by night."""

from pathlib import Path

from PIL import Image

WIDTH = 1400
GAP = 12


def cover(shots: list[Path], out: Path) -> Path:
    """Two by two, with nothing between them, so it sits well on GitHub's light and dark pages."""
    images = [Image.open(shot).convert("RGB") for shot in shots]
    width = (WIDTH - GAP) // 2
    height = round(images[0].height * width / images[0].width)
    sheet = Image.new("RGBA", (WIDTH, 2 * height + GAP))
    for index, image in enumerate(images):
        row, column = divmod(index, 2)
        place = (column * (width + GAP), row * (height + GAP))
        sheet.paste(image.resize((width, height), Image.Resampling.LANCZOS), place)
    sheet.save(out, quality=84, method=6)
    return out
