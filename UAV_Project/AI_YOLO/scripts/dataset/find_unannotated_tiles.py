
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[2]

IMAGE_DIR = BASE_DIR / "dataset/detection/images"
LABEL_DIR = BASE_DIR / "dataset/detection/labels_xml_converted"

pattern = re.compile(r"tile_x(\d+)_y(\d+)")

annotated = {
    p.stem for p in LABEL_DIR.glob("*.txt")
}

unannotated = []

for image in sorted(IMAGE_DIR.glob("*.png")):

    if image.stem in annotated:
        continue

    match = pattern.fullmatch(image.stem)

    if not match:
        continue

    x = int(match.group(1))
    y = int(match.group(2))

    unannotated.append({
        "name": image.name,
        "x": x,
        "y": y
    })

print("Total images:", len(list(IMAGE_DIR.glob("*.png"))))
print("Annotated:", len(annotated))
print("Unannotated:", len(unannotated))

print("\nUNANNOTATED TILE LIST:")

for tile in unannotated:
    print(
        f'{tile["name"]} | '
        f'x={tile["x"]}, y={tile["y"]}'
    )
