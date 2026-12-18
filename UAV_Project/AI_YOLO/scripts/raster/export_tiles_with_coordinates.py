
from pathlib import Path
import rasterio
from rasterio.windows import Window, bounds
from PIL import Image
import numpy as np

# ==========================================
# 1. CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RASTER_DIR = PROJECT_ROOT.parent / "outputs"

# Mặc định chỉ xử lý orthomosaic COG.
# Nếu thực sự có hai raster khác nhau cần xử lý,
# thêm file thứ hai vào danh sách này.
RASTER_FILES = [
    RASTER_DIR / "orthomosaic_cog.tif",
    # RASTER_DIR / "orthomosaic_raw.tif",
]

OUTPUT_ROOT = PROJECT_ROOT / "outputs" / "tiles_for_team"

TILE_SIZE = 640
OVERLAP = 0.20
STRIDE = int(TILE_SIZE * (1 - OVERLAP))

# ==========================================
# 2. IMAGE CONVERSION
# ==========================================

def save_rgb_tile(src, window, output_path):
    """Đọc một cửa sổ raster và lưu thành PNG RGB."""

    count = src.count

    if count >= 3:
        data = src.read([1, 2, 3], window=window)
    else:
        band = src.read(1, window=window)
        data = np.stack([band, band, band], axis=0)

    # Chuyển dữ liệu về uint8 nếu cần
    if data.dtype != np.uint8:
        data = data.astype(np.float32)
        low = np.nanpercentile(data, 2)
        high = np.nanpercentile(data, 98)

        if high > low:
            data = (data - low) / (high - low) * 255
        else:
            data = np.zeros_like(data)

        data = np.clip(data, 0, 255).astype(np.uint8)

    rgb = np.transpose(data, (1, 2, 0))

    # Pixel không hợp lệ / vùng NoData được tô trắng
    valid_mask = src.dataset_mask(window=window) > 0
    rgb[~valid_mask] = 255

    Image.fromarray(rgb).save(output_path)


# ==========================================
# 3. CUT RASTER AND EXPORT METADATA
# ==========================================

def process_raster(raster_path):

    if not raster_path.exists():
        print(f"[SKIP] Không tìm thấy: {raster_path}")
        return []

    output_dir = OUTPUT_ROOT / raster_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata_lines = []

    with rasterio.open(raster_path) as src:

        print(f"\nProcessing: {raster_path.name}")
        print(f"Raster size: {src.width} x {src.height}")
        print(f"CRS: {src.crs}")
        print(f"Resolution: {src.res}")

        tile_number = 0

        for y in range(0, src.height, STRIDE):
            for x in range(0, src.width, STRIDE):

                width = min(TILE_SIZE, src.width - x)
                height = min(TILE_SIZE, src.height - y)

                if width <= 0 or height <= 0:
                    continue

                window = Window(x, y, width, height)

                tile_name = (
                    f"tile_x{x:05d}_y{y:05d}.png"
                )

                tile_path = output_dir / tile_name

                save_rgb_tile(src, window, tile_path)

                # Tọa độ không gian của tile
                left, bottom, right, top = bounds(
                    window, src.transform
                )

                # Tọa độ tâm tile
                center_x = (left + right) / 2
                center_y = (bottom + top) / 2

                tile_number += 1

                metadata_lines.append(
                    f"Tile: {tile_name}\n"
                    f"Source: {raster_path.name}\n"
                    f"Width: {width}\n"
                    f"Height: {height}\n"
                    f"Pixel offset X: {x}\n"
                    f"Pixel offset Y: {y}\n"
                    f"Left: {left:.8f}\n"
                    f"Bottom: {bottom:.8f}\n"
                    f"Right: {right:.8f}\n"
                    f"Top: {top:.8f}\n"
                    f"Center X: {center_x:.8f}\n"
                    f"Center Y: {center_y:.8f}\n"
                    f"CRS: {src.crs}\n"
                    f"----------------------------------------\n"
                )

        # Xuất metadata TXT
        txt_path = output_dir / "tile_coordinates.txt"

        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(
                f"Source raster: {raster_path.name}\n"
                f"Raster width: {src.width}\n"
                f"Raster height: {src.height}\n"
                f"CRS: {src.crs}\n"
                f"Raster transform: {src.transform}\n"
                f"Tile size: {TILE_SIZE}\n"
                f"Overlap: {OVERLAP}\n"
                f"Stride: {STRIDE}\n"
                f"Total tiles: {tile_number}\n"
                f"========================================\n"
            )

            f.writelines(metadata_lines)

        print(f"Tiles created: {tile_number}")
        print(f"Images: {output_dir}")
        print(f"Coordinates: {txt_path}")

    return metadata_lines


# ==========================================
# 4. MAIN
# ==========================================

if __name__ == "__main__":

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    for raster in RASTER_FILES:
        process_raster(raster)

    print("\n================================")
    print("TILE EXPORT COMPLETED")
    print("================================")
