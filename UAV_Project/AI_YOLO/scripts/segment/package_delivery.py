"""Build a self-contained technical handoff with hashes and relative paths."""
import argparse
import csv
import hashlib
import importlib.metadata as md
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from datasets import ROOT

def copy(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dest)

def sha(p):
    with p.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()

def package(output,run,version):
    dest=ROOT/"delivery/nguoi3_20261217"
    dest.mkdir(parents=True,exist_ok=True)
    ai=dest/"AI_YOLO"
    # Exclude environments, caches and all raw archives.
    for p in (ROOT/"scripts/segment").glob("*"):
        if p.is_file() and p.suffix in (".py",".html",".ps1"):
            copy(p,ai/"scripts/segment"/p.name)
    for p in (ROOT/"dataset/segment/sources").rglob("*"):
        if p.is_file() and p.suffix in (".yaml",".csv",".txt",".png",".jpg"):
            copy(p,ai/"dataset/segment/sources"/p.relative_to(ROOT/"dataset/segment/sources"))
    for key in set([version,"4d1c202112cd"]):
        for p in (ROOT/"dataset/segment/versions"/key).rglob("*"):
            if p.is_file() and p.suffix in (".yaml",".csv",".txt",".json",".png",".jpg"):
                copy(p,ai/"dataset/segment/versions"/key/p.relative_to(ROOT/"dataset/segment/versions"/key))
    for p in (ROOT/"dataset/segment/sampling").glob("*/sampling.json"):
        copy(p,ai/"dataset/segment/sampling"/p.parent.name/p.name)
    for p in (ROOT/"dataset/audit_tif").rglob("*"):
        if p.is_file() and p.suffix in (".yaml",".txt",".png"):
            copy(p,ai/"dataset/audit_tif"/p.relative_to(ROOT/"dataset/audit_tif"))
    copy(run/"weights/best.pt",ai/"weights/best.pt")
    copy(ROOT/"runs/segment/boruszyn_90e24031a670_20261215_210419/weights/best.pt",ai/"weights/boruszyn_v2.pt")
    copy(ROOT/"runs/segment/uav_4d1c202112cd_20261215_214443/weights/best.pt",ai/"weights/floodnet_v3.pt")
    copy(ROOT/"weights/yolo26n-seg.pt",ai/"weights/yolo26n-seg.pt")
    for p in run.iterdir():
        if p.is_file() and p.suffix in (".yaml",".csv",".png"):
            copy(p,dest/"training"/p.name)
    for folder in ("val_best",):
        for p in (run/folder).rglob("*"):
            if p.is_file():
                copy(p,dest/"training"/folder/p.relative_to(run/folder))
    for p in output.rglob("*"):
        if p.is_file():
            copy(p,dest/"results"/p.relative_to(output))
    report=ROOT/"reports/evaluation_4d1c202112cd"
    for p in (report/"selection_eval").rglob("metrics.json"):
        copy(p,dest/"evaluation/selection_eval"/p.relative_to(report/"selection_eval"))
    for model in ("V2","V3","V4"):
        for p in (report/model).rglob("*"):
            if p.is_file() and p.suffix in (".json",".png",".jpg"):
                copy(p,dest/"evaluation"/model/p.relative_to(report/model))
    for p in report.glob("*.csv"):
        copy(p,dest/"evaluation"/p.name)
    for p in report.glob("*.json"):
        copy(p,dest/"evaluation"/p.name)
    for p in (ROOT/"reports").glob("*"):
        if p.is_file() and p.name in ("crs_check.json","label_encoding.csv","label_encoding.json",
            "ket_qua_floodnet.md","review_4d1c202112cd.html",f"review_{version}.html"):
            # The visual QA page links back to the package's matching AI_YOLO dataset.
            if p.name.startswith("review_"):
                copy(p,ai/"reports"/p.name)
            else:
                copy(p,dest/"evaluation"/p.name)
                if p.name=="ket_qua_floodnet.md":
                    content=(dest/"evaluation"/p.name).read_text(encoding="utf8")
                    content=content.replace("../delivery/nguoi3_20261217/","../").replace("../DATA_SOURCES.md","../AI_YOLO/DATA_SOURCES.md").replace("evaluation_4d1c202112cd/","")
                    (dest/"evaluation"/p.name).write_text(content,encoding="utf8")
    for p in (ROOT/"reports/qa").glob("*"):
        if p.name.startswith(("floodnet","boruszyn","audit_labeled","tif_background")) and p.suffix==".jpg":
            copy(p,dest/"evaluation/qa"/p.name)
    for name in ("DATA_SOURCES.md","SEGMENTATION.md","HUONG_DAN_NANG_CAP.md","run.ps1"):
        copy(ROOT/name,ai/name)
        if name in ("SEGMENTATION.md","HUONG_DAN_NANG_CAP.md"):
            content=(ai/name).read_text(encoding="utf8").replace("reports/ket_qua_floodnet.md","../evaluation/ket_qua_floodnet.md").replace("delivery/nguoi3_20261217/BAT_DAU.md","../BAT_DAU.md")
            (ai/name).write_text(content,encoding="utf8")
    copy(ROOT/"dataset/external/floodnet/provenance.json",dest/"provenance/floodnet_download.json")
    copy(ROOT/"dataset/segment/sources/floodnet/windows.csv",dest/"provenance/floodnet_windows.csv")
    copy(ROOT/"dataset/segment/sources/tif_background/windows.csv",dest/"provenance/background_windows.csv")
    copy(ROOT.parent/"reference/odm_boruszyn_kap-master/README.md",dest/"provenance/boruszyn_README.md")
    copy(ROOT.parent/"reference/odm_boruszyn_kap-master/boruszyn.png",dest/"provenance/boruszyn.png")
    for dist_name in ("ultralytics","torch","torchvision"):
        dist=md.distribution(dist_name)
        for f in dist.files or []:
            if any(s in Path(str(f)).name.lower() for s in ("license","copying","notice")):
                src=Path(dist.locate_file(f))
                if src.is_file():
                    relative=Path(str(f))
                    if relative.is_absolute() or ".." in relative.parts:
                        raise ValueError("Unexpected distribution license path")
                    copy(src,dest/"licenses"/dist_name/relative)
    names=("ultralytics","torch","torchvision","rasterio","numpy","pillow","pyproj","opencv-python","PyYAML","shapely","requests")
    deps={n:md.version(n) for n in names}
    environment=dict(python=sys.version,platform=platform.platform(),packages=deps,
                     note="Versions installed on the author's Windows CPU environment. Newer machines may require compatible binary wheels.")
    (dest/"environment.json").write_text(json.dumps(environment,indent=2),encoding="utf8")
    req="# Tested on Python 3.13, Windows CPU. Package availability depends on the selected package index.\n"
    req+="".join(f"{name}=={v}\n" for name,v in deps.items())
    (dest/"requirements.txt").write_text(req,encoding="utf8")
    delivery=dict(version=version,weights_sha256=sha(ai/"weights/best.pt"),source_sha256=json.loads((output/"checks.json").read_text())["source"]["sha256"],
                  class_names=["building","vehicle","tree_crown","road","grass"],
                  checkpoint_selection="See evaluation/selection.json for validation-only checkpoint selection.",
                  inference=json.loads((output/"metadata.json").read_text(encoding="utf8")),
                  quality_status="Technical handoff with experimental model. See report for per-domain results and limitations.")
    # Source path helps locate the supplied orthomosaic on the original machine.
    (dest/"delivery.json").write_text(json.dumps(delivery,indent=2,ensure_ascii=False),encoding="utf8")
    print(dest,flush=True)
    return dest

def archive(dest):
    files=[p for p in sorted(dest.rglob("*")) if p.is_file() and p.name!="SHA256SUMS.csv"]
    with (dest/"SHA256SUMS.csv").open("w",encoding="utf8",newline="") as fp:
        w=csv.writer(fp);w.writerow(["path","bytes","sha256"])
        for p in files:
            w.writerow([p.relative_to(dest).as_posix(),p.stat().st_size,sha(p)])
    target=dest.with_suffix(".zip")
    with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob("*")):
            if p.is_file():
                z.write(p,Path(dest.name)/p.relative_to(dest))
    with ZipFile(target) as z:
        bad=z.testzip()
        if bad:
            raise ValueError(bad)
    print(target,target.stat().st_size,sha(target),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--version",default="be5effc1a571")
    p.add_argument("--zip",action="store_true")
    a=p.parse_args()
    dest=package(a.output,a.run,a.version)
    if a.zip:
        from smoke_delivery import check
        check(dest)
        archive(dest)
