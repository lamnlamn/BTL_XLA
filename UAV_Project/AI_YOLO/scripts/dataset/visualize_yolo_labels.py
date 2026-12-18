
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parents[2]

IMAGE_DIR = BASE_DIR / "dataset/detection/images"
LABEL_DIR = BASE_DIR / "dataset/detection/labels_xml_converted"
OUTPUT_DIR = BASE_DIR / "outputs/previews/yolo_validation"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CLASS_NAMES = {
    0: "building",
    1: "vehicle",
    2: "tree_crown"
}

COLORS = {
    0: (255, 60, 60),
    1: (0, 200, 255),
    2: (0, 220, 100)
}

font = ImageFont.load_default()

for image_path in sorted(IMAGE_DIR.glob("*.png")):

    label_path = LABEL_DIR / f"{image_path.stem}.txt"

    if not label_path.exists():
        print(f"[MISSING LABEL] {image_path.name}")
        continue

    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)

    width, height = image.size

    lines = label_path.read_text(
        encoding="utf-8"
    ).strip().splitlines()

    count = 0

    for line in lines:

        if not line.strip():
            continue

        values = line.split()

        if len(values) != 5:
            print(f"[INVALID] {image_path.name}: {line}")
            continue

        class_id = int(values[0])
        xc, yc, bw, bh = map(float, values[1:])

        # YOLO normalized coordinates -> pixel coordinates
        x1 = (xc - bw / 2) * width
        y1 = (yc - bh / 2) * height
        x2 = (xc + bw / 2) * width
        y2 = (yc + bh / 2) * height

        color = COLORS[class_id]
        name = CLASS_NAMES[class_id]

        draw.rectangle(
            [x1, y1, x2, y2],
            outline=color,
            width=2
        )

        draw.text(
            (x1, max(0, y1 - 12)),
            name,
            fill=color,
            font=font
        )

        count += 1

    output_path = OUTPUT_DIR / image_path.name
    image.save(output_path)

    print(f"[OK] {image_path.name}: {count} boxes")

print("\nPreview saved to:")
print(OUTPUT_DIR)
