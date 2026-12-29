"""Contact sheets: many screenshots on one labelled image, for reviewing by eye."""

from pathlib import Path

from PIL import Image, ImageDraw


def contact_sheet(shots: list[Path], out: Path, columns: int = 3, width: int = 900) -> Path:
    label = 26
    images = []
    for shot in shots:
        image = Image.open(shot).convert("RGB")
        images.append(image.resize((width, round(image.height * width / image.width))))
    rows = [images[i : i + columns] for i in range(0, len(images), columns)]
    heights = [max(image.height for image in row) + label for row in rows]
    sheet = Image.new("RGB", (columns * (width + 8), sum(heights)), "#808080")
    draw = ImageDraw.Draw(sheet)
    top = 0
    names = iter(shots)
    for row, height in zip(rows, heights, strict=True):
        for column, image in enumerate(row):
            left = column * (width + 8)
            draw.text((left + 6, top + 5), next(names).stem, fill="white", font_size=15)
            sheet.paste(image, (left, top + label))
        top += height
    sheet.save(out)
    return out
