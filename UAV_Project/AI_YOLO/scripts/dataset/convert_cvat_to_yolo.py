
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
import math
from PIL import Image
from collections import Counter

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

ZIP_PATH = BASE_DIR / "dataset/cvat/pilot_01/annotations.zip"

IMAGE_DIR = (
    BASE_DIR / "dataset" / "detection" / "images"
)

OUTPUT_LABEL_DIR = (
    BASE_DIR / "dataset" / "detection"
    / "labels_xml_converted"
)

CLASS_MAP = {
    "building": 0,
    "vehicle": 1,
    "tree_crown": 2
}

OUTPUT_LABEL_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. READ XML FROM ZIP
# ==========================================

if not ZIP_PATH.exists():
    raise FileNotFoundError(f"Không tìm thấy: {ZIP_PATH}")

with zipfile.ZipFile(ZIP_PATH, "r") as z:
    xml_files = [
        name for name in z.namelist()
        if name.endswith("annotations.xml")
    ]

    if not xml_files:
        raise FileNotFoundError(
            "Không tìm thấy annotations.xml trong ZIP"
        )

    xml_content = z.read(xml_files[0])

root = ET.fromstring(xml_content)

image_elements = root.findall("image")

print(f"Tìm thấy {len(image_elements)} ảnh trong XML")


# ==========================================
# 3. CONVERT ROTATED BOX TO AXIS-ALIGNED BOX
# ==========================================

def convert_box(box, image_width, image_height):

    xtl = float(box.attrib["xtl"])
    ytl = float(box.attrib["ytl"])
    xbr = float(box.attrib["xbr"])
    ybr = float(box.attrib["ybr"])

    angle = float(box.attrib.get("rotation", 0))

    # Center of original rectangle
    cx = (xtl + xbr) / 2
    cy = (ytl + ybr) / 2

    # Original width and height
    width = xbr - xtl
    height = ybr - ytl

    # Convert angle to radians
    rad = math.radians(angle)

    cos_a = abs(math.cos(rad))
    sin_a = abs(math.sin(rad))

    # Axis-aligned bounding box dimensions
    new_width = width * cos_a + height * sin_a
    new_height = width * sin_a + height * cos_a

    # Calculate new corners
    new_xtl = cx - new_width / 2
    new_ytl = cy - new_height / 2

    new_xbr = cx + new_width / 2
    new_ybr = cy + new_height / 2

    # Clip coordinates to image boundaries
    new_xtl = max(0, min(new_xtl, image_width))
    new_ytl = max(0, min(new_ytl, image_height))

    new_xbr = max(0, min(new_xbr, image_width))
    new_ybr = max(0, min(new_ybr, image_height))

    # Check invalid box
    if new_xbr <= new_xtl or new_ybr <= new_ytl:
        return None

    return new_xtl, new_ytl, new_xbr, new_ybr


# ==========================================
# 4. PROCESS ALL IMAGES AND ANNOTATIONS
# ==========================================

class_counts = Counter()
rotation_counts = Counter()

total_boxes = 0
valid_boxes = 0
missing_images = []
processed_images = 0

for image_element in image_elements:

    image_name = image_element.attrib["name"]

    image_width = int(image_element.attrib["width"])
    image_height = int(image_element.attrib["height"])

    image_path = IMAGE_DIR / image_name

    # Check source image
    if not image_path.exists():
        missing_images.append(image_name)
        print(f"[MISSING IMAGE] {image_name}")
        continue

    # Verify actual image dimensions
    with Image.open(image_path) as img:
        actual_width, actual_height = img.size

    if (actual_width, actual_height) != (
        image_width, image_height
    ):
        raise ValueError(
            f"Kích thước không khớp: {image_name}"
        )

    label_path = (
        OUTPUT_LABEL_DIR /
        f"{Path(image_name).stem}.txt"
    )

    yolo_lines = []

    for box in image_element.findall("box"):

        total_boxes += 1

        class_name = box.attrib["label"]

        if class_name not in CLASS_MAP:
            raise ValueError(
                f"Class không hợp lệ: {class_name}"
            )

        angle = float(box.attrib.get("rotation", 0))

        if abs(angle % 360) > 1e-6:
            rotation_counts[class_name] += 1

        converted = convert_box(
            box,
            image_width,
            image_height
        )

        if converted is None:
            print(
                f"[INVALID BOX] {image_name}"
            )
            continue

        x1, y1, x2, y2 = converted

        # Convert to YOLO normalized xywh
        x_center = ((x1 + x2) / 2) / image_width
        y_center = ((y1 + y2) / 2) / image_height

        box_width = (x2 - x1) / image_width
        box_height = (y2 - y1) / image_height

        class_id = CLASS_MAP[class_name]

        line = (
            f"{class_id} "
            f"{x_center:.6f} "
            f"{y_center:.6f} "
            f"{box_width:.6f} "
            f"{box_height:.6f}"
        )

        yolo_lines.append(line)

        class_counts[class_name] += 1
        valid_boxes += 1

    # Write label file, including empty labels if no objects
    label_path.write_text(
        "\n".join(yolo_lines),
        encoding="utf-8"
    )

    processed_images += 1

    print(
        f"[OK] {image_name}: "
        f"{len(yolo_lines)} objects"
    )


# ==========================================
# 5. FINAL REPORT
# ==========================================

print("\n" + "=" * 45)
print("YOLO CONVERSION REPORT")
print("=" * 45)

print(f"Images in XML: {len(image_elements)}")
print(f"Images processed: {processed_images}")
print(f"Missing images: {len(missing_images)}")

print(f"\nTotal boxes in XML: {total_boxes}")
print(f"Valid YOLO boxes: {valid_boxes}")

print("\nClass statistics:")

for class_name in CLASS_MAP:
    print(
        f"{class_name}: "
        f"{class_counts[class_name]}"
    )

print("\nRotated boxes:")

for class_name in CLASS_MAP:
    print(
        f"{class_name}: "
        f"{rotation_counts[class_name]}"
    )

print("\nOutput directory:")
print(OUTPUT_LABEL_DIR)

if missing_images:
    print("\nMissing image list:")
    for name in missing_images:
        print(name)

if valid_boxes == 92 and processed_images == 20:
    print("\nSUCCESS: Dataset labels converted successfully!")
else:
    print("\nWARNING: Dataset does not match expected counts.")
