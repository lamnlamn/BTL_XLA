
from pathlib import Path
from PIL import Image
from collections import Counter
from itertools import combinations
import shutil
import re

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

IMAGE_DIR = BASE_DIR / "dataset/detection/images"
LABEL_DIR = BASE_DIR / "dataset/detection/labels_xml_converted"

OUTPUT_DIR = BASE_DIR / "dataset/detection_ready"

TRAIN_RATIO = 0.80

CLASS_NAMES = {
    0: "building",
    1: "vehicle",
    2: "tree_crown"
}

PATTERN = re.compile(r"tile_x(\d+)_y(\d+)")

# ==========================================
# 2. LOAD ONLY ANNOTATED IMAGES
# ==========================================

tiles = []

# IMPORTANT:
# Iterate over label TXT files, not all PNG images.
label_files = sorted(LABEL_DIR.glob("*.txt"))

print(f"Found {len(label_files)} annotation files")

for label_path in label_files:

    image_path = IMAGE_DIR / f"{label_path.stem}.png"

    if not image_path.exists():
        raise FileNotFoundError(
            f"Missing image: {image_path}"
        )

    match = PATTERN.fullmatch(label_path.stem)

    if not match:
        raise ValueError(
            f"Invalid tile filename: {label_path.name}"
        )

    x = int(match.group(1))
    y = int(match.group(2))

    with Image.open(image_path) as img:
        width, height = img.size

    tiles.append({
        "name": image_path.name,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "image": image_path,
        "label": label_path
    })

if len(tiles) != 20:
    raise ValueError(
        f"Expected 20 annotated images, found {len(tiles)}"
    )

print(f"Successfully loaded {len(tiles)} annotated images")


# ==========================================
# 3. UNION-FIND
# ==========================================

parent = list(range(len(tiles)))

def find(a):
    if parent[a] != a:
        parent[a] = find(parent[a])
    return parent[a]

def union(a, b):
    root_a = find(a)
    root_b = find(b)

    if root_a != root_b:
        parent[root_b] = root_a


# ==========================================
# 4. CHECK SPATIAL OVERLAP
# ==========================================

def overlap(a, b):

    ax1, ay1 = a["x"], a["y"]
    ax2 = ax1 + a["width"]
    ay2 = ay1 + a["height"]

    bx1, by1 = b["x"], b["y"]
    bx2 = bx1 + b["width"]
    by2 = by1 + b["height"]

    overlap_width = min(ax2, bx2) - max(ax1, bx1)
    overlap_height = min(ay2, by2) - max(ay1, by1)

    return overlap_width > 0 and overlap_height > 0


for i in range(len(tiles)):
    for j in range(i + 1, len(tiles)):

        if overlap(tiles[i], tiles[j]):
            union(i, j)


# ==========================================
# 5. BUILD SPATIAL GROUPS
# ==========================================

groups = {}

for i, tile in enumerate(tiles):

    root = find(i)
    groups.setdefault(root, []).append(tile)

group_list = list(groups.values())

print("\nSpatial groups:")

for group_id, group in enumerate(group_list):

    print(f"\nGroup {group_id}: {len(group)} images")

    for tile in group:
        print("  ", tile["name"])


# ==========================================
# 6. SELECT VALIDATION GROUPS
# ==========================================

total_images = len(tiles)
target_val = round(total_images * (1 - TRAIN_RATIO))

best_selection = None
best_score = float("inf")

# Enumerate all non-empty proper subsets of groups.
# This is practical when the number of groups is small.
if len(group_list) > 20:
    raise RuntimeError(
        "Too many spatial groups for exhaustive search. "
        "Use a dedicated split optimization method."
    )

for r in range(1, len(group_list)):

    for selected in combinations(range(len(group_list)), r):

        val_count = sum(
            len(group_list[i]) for i in selected
        )

        train_count = total_images - val_count

        if train_count <= 0 or val_count <= 0:
            continue

        score = abs(val_count - target_val)

        if score < best_score:
            best_score = score
            best_selection = selected

if best_selection is None:
    raise RuntimeError(
        "Cannot split spatial groups without overlap leakage. "
        "The annotated tiles may all belong to one connected group."
    )

val_group_ids = set(best_selection)

train_tiles = []
val_tiles = []

for group_id, group in enumerate(group_list):

    if group_id in val_group_ids:
        val_tiles.extend(group)
    else:
        train_tiles.extend(group)


# ==========================================
# 7. COPY IMAGES AND LABELS
# ==========================================

def copy_split(tile_list, split_name):

    image_out = OUTPUT_DIR / "images" / split_name
    label_out = OUTPUT_DIR / "labels" / split_name

    image_out.mkdir(parents=True, exist_ok=True)
    label_out.mkdir(parents=True, exist_ok=True)

    class_counter = Counter()
    total_boxes = 0

    for tile in tile_list:

        shutil.copy2(
            tile["image"],
            image_out / tile["image"].name
        )

        shutil.copy2(
            tile["label"],
            label_out / tile["label"].name
        )

        lines = tile["label"].read_text(
            encoding="utf-8"
        ).splitlines()

        for line in lines:

            if not line.strip():
                continue

            values = line.split()

            if len(values) != 5:
                raise ValueError(
                    f"Invalid YOLO line: {tile['label']}"
                )

            class_id = int(values[0])
            coords = list(map(float, values[1:]))

            if class_id not in CLASS_NAMES:
                raise ValueError(f"Unknown class: {class_id}")

            if not all(0 <= v <= 1 for v in coords):
                raise ValueError(
                    f"Invalid coordinates: {tile['label']}"
                )

            class_counter[class_id] += 1
            total_boxes += 1

    return total_boxes, class_counter


train_boxes, train_counts = copy_split(train_tiles, "train")
val_boxes, val_counts = copy_split(val_tiles, "val")


# ==========================================
# 8. GENERATE data.yaml
# ==========================================

# Ultralytics resolves these paths from the YAML folder when 'path' is omitted.
yaml_content = """train: images/train
val: images/val

names:
  0: building
  1: vehicle
  2: tree_crown
"""

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

(OUTPUT_DIR / "data.yaml").write_text(
    yaml_content,
    encoding="utf-8"
)


# ==========================================
# 9. FINAL REPORT
# ==========================================

print("\n" + "=" * 45)
print("DATASET SPLIT REPORT")
print("=" * 45)

print(f"Annotated images: {total_images}")
print(f"Spatial groups: {len(group_list)}")

print(f"\nTrain images: {len(train_tiles)}")
print(f"Validation images: {len(val_tiles)}")

print("\nVALIDATION TILE LIST:")

for tile in val_tiles:
    print("  ", tile["name"])

print("\nTRAIN TILE LIST:")

for tile in train_tiles:
    print("  ", tile["name"])

print(f"\nTrain boxes: {train_boxes}")
print(f"Validation boxes: {val_boxes}")
print(f"Total boxes: {train_boxes + val_boxes}")

print("\nClass distribution:")

for class_id, class_name in CLASS_NAMES.items():

    print(
        f"{class_name:12s} | "
        f"Train: {train_counts[class_id]:2d} | "
        f"Val: {val_counts[class_id]:2d}"
    )

print("\nOutput directory:")
print(OUTPUT_DIR)

print("\nSUCCESS: Dataset split completed!")
