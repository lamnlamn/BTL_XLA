
from pathlib import Path
import rasterio

# Xác định thư mục gốc của dự án UAV
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Hai file Orthomosaic cần kiểm tra
FILES = [
    PROJECT_ROOT / "outputs" / "orthomosaic_cog.tif",
    PROJECT_ROOT / "outputs" / "orthomosaic_raw.tif"
]


def inspect_raster(file_path):

    print("\n" + "=" * 60)
    print("FILE:", file_path.name)
    print("=" * 60)

    if not file_path.exists():
        print("ERROR: File not found!")
        return

    try:
        with rasterio.open(file_path) as src:

            print("Driver:", src.driver)
            print("Width:", src.width)
            print("Height:", src.height)

            print("Number of bands:", src.count)
            print("Data types:", src.dtypes)

            print("CRS:", src.crs)
            print("Resolution:", src.res)
            print("Bounds:", src.bounds)

            print("NoData:", src.nodata)
            print("Transform:", src.transform)

            print(
                "Color interpretation:",
                [c.name for c in src.colorinterp]
            )

            print(
                "Compression:",
                src.profile.get("compress")
            )

            print("Block shapes:", src.block_shapes)

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":

    for file_path in FILES:
        inspect_raster(file_path)
