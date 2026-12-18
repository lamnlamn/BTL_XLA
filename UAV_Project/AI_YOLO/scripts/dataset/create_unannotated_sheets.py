
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

BASE_DIR = Path(__file__).resolve().parents[2]

IMAGE_DIR = BASE_DIR / "dataset/detection/images"
LABEL_DIR = BASE_DIR / "dataset/detection/labels_xml_converted"

OUTPUT_DIR = BASE_DIR / "outputs/previews/unannotated_sheets"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SHEET_SIZE = 20
COLS = 4
THUMB_W = 240
THUMB_H = 240
CELL_W = 260
CELL_H = 275

annotated = {
    p.stem for p in LABEL_DIR.glob("*.txt")
}

images = sorted([
    p for p in IMAGE_DIR.glob("*.png")
    if p.stem not in annotated
])

print("Unannotated images:", len(images))

font = ImageFont.load_default()

total_sheets = math.ceil(len(images) / SHEET_SIZE)

for sheet_index in range(total_sheets):

    batch = images[
        sheet_index * SHEET_SIZE:
        (sheet_index + 1) * SHEET_SIZE
    ]

    rows = math.ceil(len(batch) / COLS)

    sheet = Image.new(
        "RGB",
        (COLS * CELL_W, rows * CELL_H),
        "white"
    )

    draw = ImageDraw.Draw(sheet)

    for i, image_path in enumerate(batch):

        img = Image.open(image_path).convert("RGB")
        img.thumbnail((THUMB_W, THUMB_H))

        col = i % COLS
        row = i // COLS

        x = col * CELL_W
        y = row * CELL_H

        image_x = x + (CELL_W - img.width) // 2

        sheet.paste(img, (image_x, y))

        draw.text(
            (x + 5, y + 245),
            image_path.name,
            fill="black",
            font=font
        )

    output_path = (
        OUTPUT_DIR /
        f"unannotated_sheet_{sheet_index + 1:02d}.jpg"
    )

    sheet.save(output_path, quality=92)

    print("[OK]", output_path)

print("\nAll contact sheets created!")
