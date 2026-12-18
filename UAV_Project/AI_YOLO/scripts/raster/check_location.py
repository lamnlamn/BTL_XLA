
from pathlib import Path
import rasterio
from pyproj import Transformer

# Thư mục gốc của dự án
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Tìm file COG với cả hai phần mở rộng
candidates = [
    PROJECT_ROOT / "outputs" / "orthomosaic_cog.tif",
    PROJECT_ROOT / "outputs" / "orthomosaic_cog.tiff",
]

raster_path = next((p for p in candidates if p.exists()), None)

if raster_path is None:
    print("KHONG TIM THAY FILE orthomosaic_cog!")
    print("Cac file hien co trong outputs:")
    for p in (PROJECT_ROOT / "outputs").glob("*"):
        print(p.name)
    raise FileNotFoundError("Kiem tra lai ten va vi tri file raster.")

with rasterio.open(raster_path) as src:
    print("File:", raster_path.name)
    print("CRS:", src.crs)
    print("Bounds:", src.bounds)

    if src.crs is None:
        raise ValueError("Raster chua co CRS. Khong the chuyen doi toa do.")

    # Tính tọa độ tâm ảnh trong hệ tọa độ bản đồ
    center_x = (src.bounds.left + src.bounds.right) / 2
    center_y = (src.bounds.bottom + src.bounds.top) / 2

    # Chuyển sang kinh độ, vĩ độ WGS84
    transformer = Transformer.from_crs(
        src.crs,
        "EPSG:4326",
        always_xy=True
    )

    longitude, latitude = transformer.transform(center_x, center_y)

    print("\nTOA DO TAM ANH:")
    print(f"Longitude: {longitude:.6f}")
    print(f"Latitude:  {latitude:.6f}")
