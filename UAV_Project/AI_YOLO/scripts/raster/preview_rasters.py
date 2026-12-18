
from pathlib import Path

import numpy as np
import rasterio
import matplotlib.pyplot as plt

from rasterio.enums import Resampling


# Thư mục dự án
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Nơi lưu ảnh xem trước
PREVIEW_DIR = PROJECT_ROOT / "AI_YOLO/outputs/previews"
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

FILES = [
    PROJECT_ROOT / "outputs" / "orthomosaic_cog.tif",
    PROJECT_ROOT / "outputs" / "orthomosaic_raw.tif"
]


def create_preview(file_path):

    print(f"\nProcessing: {file_path.name}")

    if not file_path.exists():
        print("File not found:", file_path)
        return

    with rasterio.open(file_path) as src:

        # Giảm kích thước ảnh để xem trước
        scale = min(1, 1500 / max(src.width, src.height))

        width = max(1, int(src.width * scale))
        height = max(1, int(src.height * scale))

        # Đọc ba band RGB
        rgb = src.read(
            [1, 2, 3],
            out_shape=(3, height, width),
            resampling=Resampling.bilinear
        )

        # Đọc band Alpha
        alpha = src.read(
            4,
            out_shape=(height, width),
            resampling=Resampling.nearest
        )

        # Chuyển RGB từ (3, H, W) sang (H, W, 3)
        rgb = np.moveaxis(rgb, 0, -1).astype(np.float32)

        # Chuẩn hóa Alpha về khoảng 0-1
        alpha = alpha.astype(np.float32) / 255.0

        # Ghép vùng trong suốt lên nền trắng
        rgb = (
            rgb * alpha[..., None]
            + 255 * (1 - alpha[..., None])
        )

        rgb = np.clip(rgb, 0, 255).astype(np.uint8)

        # Thống kê Alpha
        transparent = np.count_nonzero(alpha == 0)
        total = alpha.size

        print("Image size:", src.width, "x", src.height)
        print("CRS:", src.crs)
        print("Transparent pixels:",
              f"{transparent / total * 100:.2f}%")

        # Lưu ảnh xem trước
        output_path = PREVIEW_DIR / (
            file_path.stem + "_preview.png"
        )

        plt.imsave(output_path, rgb)

        print("Saved:", output_path)


if __name__ == "__main__":

    for file_path in FILES:
        create_preview(file_path)

    print("\nPreview completed!")
