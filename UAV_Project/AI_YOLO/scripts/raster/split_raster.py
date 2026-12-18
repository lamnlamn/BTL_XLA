
from pathlib import Path
import csv
import json
import math

import numpy as np
import rasterio
from rasterio.enums import ColorInterp
from rasterio.windows import Window
from PIL import Image


# ============================================================
# 1. CAU HINH
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RASTER_PATH = PROJECT_ROOT.parent / "outputs" / "orthomosaic_cog.tif"

OUTPUT_DIR = PROJECT_ROOT / "dataset" / "detection" / "images"
METADATA_DIR = PROJECT_ROOT.parent / "outputs"

TILE_SIZE = 640
OVERLAP = 0.20

# Bo qua tile neu ty le pixel hop le nho hon nguong nay
MIN_VALID_RATIO = 0.50

# ============================================================
# 2. TAO THU MUC
# ============================================================

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
METADATA_DIR.mkdir(parents=True, exist_ok=True)

if not RASTER_PATH.exists():
    raise FileNotFoundError(
        f"Khong tim thay raster: {RASTER_PATH}"
    )

# ============================================================
# 3. HAM TAO DANH SACH VI TRI TILE
# ============================================================

def generate_positions(image_length, tile_size, stride):
    """
    Tao cac vi tri bat dau cua tile tren mot chieu.

    Tile cuoi cung duoc can sat mep anh de tranh bo sot
    phan du lieu o bien.
    """

    if image_length <= tile_size:
        return [0]

    positions = list(range(0, image_length - tile_size + 1, stride))

    last_position = image_length - tile_size

    if positions[-1] != last_position:
        positions.append(last_position)

    return positions


# ============================================================
# 4. DOC RASTER VA CHIA TILE
# ============================================================

stride = int(TILE_SIZE * (1 - OVERLAP))

metadata_rows = []

print("Raster:", RASTER_PATH)
print("Tile size:", TILE_SIZE)
print("Overlap:", OVERLAP)
print("Stride:", stride)

with rasterio.open(RASTER_PATH) as src:

    width = src.width
    height = src.height

    print("\nTHONG TIN RASTER")
    print("Width:", width)
    print("Height:", height)
    print("CRS:", src.crs)
    print("Bands:", src.count)

    # Tim band Alpha
    if ColorInterp.alpha in src.colorinterp:
        alpha_band = src.colorinterp.index(ColorInterp.alpha) + 1
        print("Alpha band:", alpha_band)
    else:
        alpha_band = None
        print("Khong tim thay Alpha band, su dung dataset mask.")

    # Tao danh sach vi tri tile
    x_positions = generate_positions(width, TILE_SIZE, stride)
    y_positions = generate_positions(height, TILE_SIZE, stride)

    total_tiles = len(x_positions) * len(y_positions)

    print("\nSO TILE DU KIEN:", total_tiles)

    tile_number = 0
    saved_tiles = 0
    skipped_tiles = 0

    for y in y_positions:
        for x in x_positions:

            tile_number += 1

            # Kich thuoc tile tai bien anh co the nho hon 640
            tile_width = min(TILE_SIZE, width - x)
            tile_height = min(TILE_SIZE, height - y)

            window = Window(
                col_off=x,
                row_off=y,
                width=tile_width,
                height=tile_height
            )

            # Doc RGB
            rgb = src.read(
                indexes=[1, 2, 3],
                window=window
            )

            # Chuyen tu (3, H, W) sang (H, W, 3)
            rgb = np.transpose(rgb, (1, 2, 0))

            # Xac dinh pixel hop le
            if alpha_band is not None:
                alpha = src.read(
                    alpha_band,
                    window=window
                )
                valid_mask = alpha > 0
            else:
                valid_mask = (
                    src.dataset_mask(window=window) > 0
                )

            valid_ratio = float(np.mean(valid_mask))

            # Bo qua tile co qua nhieu vung trong suot
            if valid_ratio < MIN_VALID_RATIO:
                skipped_tiles += 1
                print(
                    f"Skip tile {tile_number}: "
                    f"valid={valid_ratio:.2%}"
                )
                continue

            # Chuyen pixel khong hop le thanh mau trang
            rgb[~valid_mask] = [255, 255, 255]

            # Tao ten file
            tile_name = (
                f"tile_x{x:05d}_y{y:05d}.png"
            )

            tile_path = OUTPUT_DIR / tile_name

            # Luu anh RGB
            Image.fromarray(rgb.astype(np.uint8)).save(
                tile_path
            )

            saved_tiles += 1

            # Luu metadata
            metadata_rows.append({
                "tile_name": tile_name,
                "x_offset": x,
                "y_offset": y,
                "width": tile_width,
                "height": tile_height,
                "valid_ratio": round(valid_ratio, 6),
                "source_raster": RASTER_PATH.name
            })

            print(
                f"Saved {tile_name} "
                f"({valid_ratio:.1%} valid)"
            )


# ============================================================
# 5. LUU CSV METADATA
# ============================================================

csv_path = METADATA_DIR / "tiles_metadata.csv"

with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:

    fieldnames = [
        "tile_name",
        "x_offset",
        "y_offset",
        "width",
        "height",
        "valid_ratio",
        "source_raster"
    ]

    writer = csv.DictWriter(
        f,
        fieldnames=fieldnames
    )

    writer.writeheader()
    writer.writerows(metadata_rows)


# ============================================================
# 6. LUU THONG TIN RASTER GOC
# ============================================================

with rasterio.open(RASTER_PATH) as src:

    raster_info = {
        "source_raster": RASTER_PATH.name,
        "width": src.width,
        "height": src.height,
        "crs": str(src.crs) if src.crs else None,
        "transform": list(src.transform)[:6],
        "tile_size": TILE_SIZE,
        "overlap": OVERLAP,
        "stride": stride,
        "min_valid_ratio": MIN_VALID_RATIO,
        "saved_tiles": saved_tiles,
        "skipped_tiles": skipped_tiles
    }

json_path = METADATA_DIR / "raster_info.json"

with open(json_path, "w", encoding="utf-8") as f:
    json.dump(
        raster_info,
        f,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# 7. TONG KET
# ============================================================

print("\n" + "=" * 50)
print("HOAN THANH CHIA RASTER")
print("=" * 50)

print("Tong tile:", total_tiles)
print("Tile da luu:", saved_tiles)
print("Tile bi bo qua:", skipped_tiles)

print("Thu muc anh:", OUTPUT_DIR)
print("Metadata CSV:", csv_path)
print("Raster info JSON:", json_path)
