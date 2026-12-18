"""Build an immutable YOLO instance-segmentation snapshot from named sources."""
import csv
import hashlib
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
import yaml
from PIL import Image
from shapely.geometry import Polygon
from shapely.validation import explain_validity

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "dataset/segment"
SOURCES = BASE / "sources"
NAMES = ["building", "vehicle", "tree_crown", "road", "grass"]
SPLITS = ("train", "val", "test")


def class_map(src):
    yaml_path = src / "data.yaml"
    config = yaml.safe_load(yaml_path.read_text(encoding="utf-8-sig"))
    names = config["names"]
    if isinstance(names, dict):
        names = [n for i, n in sorted((int(k), v) for k, v in names.items())]
        if {int(i) for i in config["names"]} != set(range(len(names))):
            raise ValueError(f"{src}: class indices must start at 0 and be consecutive")
    names = ["tree_crown" if x == "tree" else x for x in names]
    if len(names) != len(NAMES) or set(names) != set(NAMES):
        raise ValueError(f"{src}: expected five classes {NAMES}, got {names}")
    return [NAMES.index(n) for n in names]


def parse_label(file, mapping):
    lines, counts = [], Counter()
    for n, line in enumerate(file.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        at = f"{file}:{n}"
        fields = line.split()
        cls = int(fields[0])
        coords = list(map(float, fields[1:]))
        if not 0 <= cls < len(mapping) or len(coords) < 6 or len(coords) % 2:
            raise ValueError(f"{at}: need class + polygon, not detection box")
        if not all(0 <= x <= 1 for x in coords):
            raise ValueError(f"{at}: normalized coordinates required")
        poly = Polygon(zip(coords[::2], coords[1::2]))
        if not poly.is_valid or poly.area <= 0:
            raise ValueError(f"{at}: {explain_validity(poly)}")
        row = str(mapping[cls]) + " " + " ".join(map(str, coords))
        if row in lines:
            raise ValueError(f"{at}: duplicate polygon")
        lines.append(row)
        counts[NAMES[mapping[cls]]] += 1
    return "".join(line + "\n" for line in lines), counts


def pairs(src):
    # Accept images/train + labels/train or train/images + train/labels.
    for split in SPLITS:
        choices = [(src/"images"/split, src/"labels"/split), (src/split/"images", src/split/"labels")]
        if split == "val":
            choices.append((src/"valid/images", src/"valid/labels"))
        used = [(a,b) for a,b in choices if a.exists() or b.exists()]
        if not used:
            continue
        if len(used) > 1:
            raise ValueError(f"{src}: ambiguous layout for {split}")
        a,b = used[0]
        images = sorted(f for f in a.iterdir() if f.suffix.lower() in {".png",".jpg",".jpeg",".bmp",".webp"})
        labels = {f.stem:f for f in b.glob("*.txt")}
        if {f.stem for f in images} != set(labels) or len(images) != len(labels):
            raise ValueError(f"{src}/{split}: image and label names must match exactly. Use empty txt only for reviewed background.")
        for image in images:
            yield split, image, labels[image.stem]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(base=BASE, candidate=None):
    sources = base/"sources"
    entries, pixels, ids = [], {}, set()
    counts = {s:Counter() for s in SPLITS}
    files = []
    packs = [s for s in sources.iterdir() if s.is_dir() and not s.name.startswith(".")]
    if candidate is not None:
        packs.append(candidate)
    for src in sorted(packs, key=lambda p:p.name):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", src.name):
            raise ValueError(f"Use a short ASCII source ID: {src.name}")
        mapping = class_map(src)
        num = len(files)
        for split, img, label in pairs(src):
            stem = f"{src.name}__{img.stem}"
            if stem.casefold() in ids:
                raise ValueError(f"Duplicate tile ID: {stem}")
            ids.add(stem.casefold())
            with Image.open(img) as im:
                if im.getexif().get(274,1) != 1 or im.mode != "RGB" or min(im.size)<10:
                    raise ValueError(f"{img}: use RGB, upright image without EXIF rotation")
                ph = digest(str(im.size).encode()+im.tobytes())
            if ph in pixels:
                raise ValueError(f"Repeated pixels: {img} and {pixels[ph]}")
            pixels[ph] = img
            txt, c = parse_label(label, mapping)
            counts[split].update(c)
            out = stem + img.suffix.lower()
            entries.append(dict(source=src.name, split=split, image=out,
                                original=img.relative_to(src).as_posix(),
                                sha256=digest(img.read_bytes()), label_sha256=digest(txt.encode()),
                                **{k:c[k] for k in NAMES}))
            files.append((split, out, img, txt))
        if len(files) == num:
            raise ValueError(f"No paired images in {src}")
    for s in ("train","val"):
        missing = set(NAMES) - set(counts[s])
        if missing:
            raise ValueError(f"{s} missing classes: {sorted(missing)}")
    key = digest(json.dumps([NAMES,entries],sort_keys=True).encode())[:12]
    dest = base/"versions"/key
    info = dict(version=key, images=dict(Counter(r["split"] for r in entries)), polygons=counts)
    config = {s:"images/"+s for s in SPLITS if s in info["images"]}
    config["names"] = NAMES
    config_text = yaml.safe_dump(config,sort_keys=False)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if (dest/"data.yaml").read_text(encoding="utf8") != config_text:
            raise ValueError(f"Changed config: {dest}")
        for r in entries:
            path = dest/"images"/r["split"]/r["image"]
            label = dest/"labels"/r["split"]/(path.stem+".txt")
            if digest(path.read_bytes()) != r["sha256"] or digest(label.read_bytes()) != r["label_sha256"]:
                raise ValueError(f"Changed snapshot: {path}")
        for s in SPLITS:
            for directory, ext in (("images",None), ("labels",".txt")):
                actual = {f.name for f in (dest/directory/s).glob("*") if f.is_file()}
                expected = {Path(r["image"]).with_suffix(ext).name if ext else r["image"]
                            for r in entries if r["split"]==s}
                if actual != expected:
                    raise ValueError(f"Changed snapshot: {dest}/{directory}/{s}")
    else:
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            work = Path(tmp)/key
            for split, out, img, text in files:
                for side in ("images","labels"):
                    (work/side/split).mkdir(parents=True,exist_ok=True)
                shutil.copyfile(img, work/"images"/split/out)
                (work/"labels"/split/(Path(out).stem+".txt")).write_bytes(text.encode())
            (work/"data.yaml").write_text(config_text,encoding="utf8")
            (work/"summary.json").write_text(json.dumps(info,indent=2),encoding="utf8")
            with (work/"manifest.csv").open("w",encoding="utf-8-sig",newline="") as f:
                writer = csv.DictWriter(f,fieldnames=entries[0])
                writer.writeheader()
                writer.writerows(entries)
            work.rename(dest)
    print(json.dumps(info,ensure_ascii=False),flush=True)
    print(dest/"data.yaml",flush=True)
    return dest/"data.yaml"


if __name__ == "__main__":
    build()
