"""Stage and verify a YOLO-seg directory/ZIP or CVAT for images XML/ZIP before importing."""
import argparse
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile
import yaml
from PIL import Image
from datasets import BASE, NAMES, build, pairs, class_map


def unpack(archive, target):
    with ZipFile(archive) as z:
        for item in z.infolist():
            if item.is_dir():
                continue
            dest = (target/item.filename).resolve()
            if not dest.is_relative_to(target.resolve()) or ":" in item.filename:
                raise ValueError(f"Invalid filename in ZIP: {item.filename}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as inp, dest.open("xb") as out:
                shutil.copyfileobj(inp, out)


def convert_xml(xml, folder, target, split):
    root = ET.parse(xml).getroot()
    if root.findall("track") or not root.findall("image"):
        raise ValueError("Export CVAT for images with polygons, not track annotations")
    images, labels = target/"images"/split, target/"labels"/split
    images.mkdir(parents=True)
    labels.mkdir(parents=True)
    indexed = {}
    for f in folder.rglob("*"):
        if f.is_file() and f.suffix.lower() in {".jpg",".jpeg",".png",".bmp",".webp"}:
            if f.name in indexed:
                raise ValueError(f"Ambiguous filename: {f.name}")
            indexed[f.name] = f
    for im in root.findall("image"):
        name = Path(im.attrib["name"]).name
        if name not in indexed:
            raise ValueError(f"Missing {name}. Use --images to supply original annotated tiles.")
        src = indexed[name]
        w,h = int(im.attrib["width"]),int(im.attrib["height"])
        with Image.open(src) as photo:
            if photo.size != (w,h):
                raise ValueError(f"Different dimensions for {name}")
        if not len(im):
            raise ValueError(f"{name}: no polygons. Exclude unfinished frames or use YOLO empty txt for confirmed negatives.")
        lines = []
        for obj in im:
            if obj.tag != "polygon":
                raise ValueError(f"{name}: expected polygon, got {obj.tag}")
            label = obj.attrib["label"]
            idx = NAMES.index("tree_crown" if label=="tree" else label)
            coords = []
            for xy in obj.attrib["points"].split(";"):
                x,y = map(float,xy.split(","))
                coords.extend([x/w,y/h])
            lines.append(f"{idx} " + " ".join(f"{x:.8f}" for x in coords))
        with (labels/(src.stem+".txt")).open("x",encoding="utf8") as f:
            f.write("\n".join(lines)+"\n")
        shutil.copyfile(src,images/name)
    (target/"data.yaml").write_text(yaml.safe_dump({"names":NAMES,split:"images/"+split}),encoding="utf8")


def import_data(source, name, images=None, split="train", base=BASE):
    if not re.fullmatch("[A-Za-z0-9_-]+",name):
        raise ValueError("Use a short dataset ID, e.g. campus_01")
    sources=base/"sources"
    sources.mkdir(exist_ok=True,parents=True)
    dest=sources/name
    if dest.exists():
        raise FileExistsError(f"{dest} already exists, choose a new ID")
    with tempfile.TemporaryDirectory(prefix=".incoming_",dir=sources) as stage:
        temp = Path(stage)
        candidate = temp/name
        source = source.resolve(strict=True)
        if source.suffix.lower()==".zip" and source.is_file():
            unpack(source, temp/".zip")
            source = temp/".zip"
        xmls = list(source.rglob("annotations.xml")) if source.is_dir() else [source]
        yamls = list(source.rglob("data.yaml")) if source.is_dir() else []
        if len(xmls)+len(yamls)!=1:
            raise ValueError("Provide exactly one data.yaml or CVAT annotations.xml")
        if xmls:
            convert_xml(xmls[0], images or (source if source.is_dir() else source.parent),candidate,split)
        else:
            src=yamls[0].parent
            mapping=class_map(src)
            candidate.mkdir()
            config={"names":[NAMES[i] for i in mapping]}
            for partition, img, lab in pairs(src):
                config[partition]="images/"+partition
                for file,side in ((img,"images"), (lab,"labels")):
                    folder = candidate/side/partition
                    folder.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(file,folder/file.name)
            (candidate/"data.yaml").write_text(yaml.safe_dump(config),encoding="utf8")
        version = build(base,candidate)
        candidate.rename(dest)
        return version


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",help="New unique dataset ID")
    p.add_argument("source",type=Path,help="YOLO directory, ZIP, or CVAT XML")
    p.add_argument("--images",type=Path,help="Original images if CVAT XML has none")
    p.add_argument("--split",choices=("train","val","test"),help="CVAT only. YOLO keeps its original splits.")
    args=p.parse_args()
    import_data(args.source,args.name,args.images,args.split or "train")
    print("Imported",args.name)
