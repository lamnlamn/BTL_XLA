"""Kiểm kê ảnh và nhãn V1. Chỉ ghi báo cáo, không thay đổi tập dữ liệu."""
import csv
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "dataset/detection"
READY = ROOT / "dataset/detection_ready"
PILOT = ROOT / "dataset/cvat/pilot_01/images"
PRED = ROOT / "runs/detect/uav_prediction_v1"
CLASSES = ("building", "vehicle", "tree_crown")


def index(folder, suffix):
    return {file.stem: file for file in folder.glob("*" + suffix)}


def counts(path, prediction=False):
    result = Counter()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        key = int(parts[0])
        values = list(map(float, parts[1:]))
        if (key not in range(len(CLASSES)) or len(values) != (5 if prediction else 4)
                or not all(0 <= v <= 1 for v in values)):
            raise ValueError(f"{path}:{number} — sai định dạng YOLO")
        x, y, w, h = values[:4]
        # Sai số do lưu tọa độ chuẩn hóa với 6 chữ số thập phân.
        if min(w, h) <= 0 or min(x - w/2, y - h/2, 1 - x - w/2, 1 - y - h/2) < -1e-6:
            raise ValueError(f"{path}:{number} — khung ngoài ảnh hoặc rỗng")
        result[CLASSES[key]] += 1
    return result


def overlap(a, b):
    x, y, w, h = a
    u, v, s, t = b
    return x < u+s and u < x+w and y < v+t and v < y+h


def spatial_groups(rects, splits):
    groups = {}
    for name in sorted(splits):
        if name in groups:
            continue
        group_id = len(set(groups.values())) + 1
        groups[name] = group_id
        pending = [name]
        while pending:
            current = pending.pop()
            for other in splits:
                if not overlap(rects[current], rects[other]):
                    continue
                if splits[current] != splits[other]:
                    raise ValueError(f"Train và val giao nhau ở {current} và {other}")
                if other not in groups:
                    groups[other] = group_id
                    pending.append(other)
    return groups


def main():
    images = index(SOURCE / "images", ".png")
    labels = index(SOURCE / "labels_xml_converted", ".txt")
    pilot = index(PILOT, ".png")
    predictions = index(PRED / "labels", ".txt")
    with (ROOT.parent / "outputs/tiles_metadata.csv").open(encoding="utf-8-sig", newline="") as f:
        tiles = list(csv.DictReader(f))
    rects = {Path(r["tile_name"]).stem: tuple(int(r[k]) for k in
             ("x_offset", "y_offset", "width", "height")) for r in tiles}
    if not images or len(tiles) != len(images) or images.keys() != rects.keys():
        raise ValueError("Ảnh cắt không khớp với tiles_metadata.csv")
    if images.keys() != index(PRED, ".jpg").keys() or not predictions.keys() <= images.keys():
        raise ValueError("Kết quả dự đoán V1 không khớp bộ ảnh cắt")
    if not labels or labels.keys() != pilot.keys() or not labels.keys() <= images.keys():
        raise ValueError("Nhãn không khớp với ảnh CVAT và ảnh cắt")

    splits = {}
    for split in ("train", "val"):
        xs = index(READY / "images" / split, ".png")
        ys = index(READY / "labels" / split, ".txt")
        if not xs or xs.keys() != ys.keys() or xs.keys() & splits.keys() or not xs.keys() <= labels.keys():
            raise ValueError(f"Sai cặp ảnh và nhãn hoặc trùng ảnh ở tập {split}")
        for name in xs:
            if not (images[name].read_bytes() == xs[name].read_bytes() == pilot[name].read_bytes()
                    and labels[name].read_bytes() == ys[name].read_bytes()):
                raise ValueError(f"Bản sao khác dữ liệu gốc ở {name}")
            splits[name] = split
    if splits.keys() != labels.keys():
        raise ValueError("Còn ảnh đã gán nhãn chưa chia tập")

    groups = spatial_groups(rects, splits)
    rows = []
    for name, rect in rects.items():
        x, y, w, h = rect
        with Image.open(images[name]) as im:
            if im.size != (w, h) or name != f"tile_x{x:05d}_y{y:05d}":
                raise ValueError(f"Sai kích thước hoặc tọa độ ở {name}")
        gt = counts(labels[name]) if name in labels else None
        pred = counts(predictions[name], True) if name in predictions else Counter()
        overlaps = Counter(s for tile, s in splits.items()
                           if tile != name and overlap(rect, rects[tile]))
        rows.append(dict(tile=images[name].name, x=x, y=y, width=w, height=h,
                         split=splits.get(name, "unlabeled"), group=groups.get(name, ""),
                         overlaps_train=overlaps["train"], overlaps_val=overlaps["val"],
                         **{f"gt_{c}": gt[c] if gt is not None else "" for c in CLASSES},
                         **{f"pred_{c}": pred[c] for c in CLASSES}))

    out = ROOT / "reports/tiles_v1.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Số ảnh theo tập:", dict(Counter(r["split"] for r in rows)))
    for group in sorted(set(groups.values())):
        subset = [r for r in rows if r["group"] == group]
        print(group, subset[0]["split"], len(subset), "ảnh",
              {c: sum(r[f"gt_{c}"] for r in subset) for c in CLASSES})
    print("Dự đoán V1:", {c: sum(r[f"pred_{c}"] for r in rows) for c in CLASSES})
    print(out)


if __name__ == "__main__":
    main()
