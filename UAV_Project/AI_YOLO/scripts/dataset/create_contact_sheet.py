
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

PROJECT_ROOT = Path(__file__).resolve().parents[2]

IMAGE_DIR = PROJECT_ROOT / "dataset" / "detection" / "images"
OUTPUT_DIR = PROJECT_ROOT / "outputs/previews" / "contact_sheets"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Moi trang hien thi 24 tile
IMAGES_PER_PAGE = 24

# Kich thuoc thumbnail
THUMB_WIDTH = 240
THUMB_HEIGHT = 240

# Kich thuoc chu thich
LABEL_HEIGHT = 35

image_files = sorted(IMAGE_DIR.glob("*.png"))

if not image_files:
    raise FileNotFoundError("Khong tim thay anh tile!")

try:
    font = ImageFont.truetype("arial.ttf", 15)
except OSError:
    font = ImageFont.load_default()

total_images = len(image_files)
total_pages = math.ceil(total_images / IMAGES_PER_PAGE)

print("Tong so tile:", total_images)
print("So trang contact sheet:", total_pages)

for page in range(total_pages):

    start = page * IMAGES_PER_PAGE
    end = min(start + IMAGES_PER_PAGE, total_images)

    current_files = image_files[start:end]

    columns = 4
    rows = math.ceil(len(current_files) / columns)

    cell_width = THUMB_WIDTH
    cell_height = THUMB_HEIGHT + LABEL_HEIGHT

    sheet = Image.new(
        "RGB",
        (columns * cell_width, rows * cell_height),
        "white"
    )

    draw = ImageDraw.Draw(sheet)

    for index, image_path in enumerate(current_files):

        image = Image.open(image_path).convert("RGB")
        image.thumbnail((THUMB_WIDTH, THUMB_HEIGHT))

        col = index % columns
        row = index // columns

        x = col * cell_width
        y = row * cell_height

        # Can giua thumbnail
        image_x = x + (THUMB_WIDTH - image.width) // 2
        image_y = y + (THUMB_HEIGHT - image.height) // 2

        sheet.paste(image, (image_x, image_y))

        # Ten file ben duoi thumbnail
        draw.text(
            (x + 5, y + THUMB_HEIGHT + 5),
            image_path.name,
            fill="black",
            font=font
        )

    output_path = OUTPUT_DIR / f"contact_sheet_{page + 1:02d}.jpg"

    sheet.save(output_path, quality=90)

    print("Saved:", output_path)

print("\nHoan thanh tao contact sheets!")
