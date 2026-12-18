"""Create a lean V5 handoff with one canonical copy of the labeled source images."""
import argparse,csv,hashlib,importlib.metadata as md,json,platform,shutil,sys
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from datasets import ROOT
from package_delivery import copy,sha

DEST=ROOT/"delivery/nguoi3_v5_20261217"
BASE=ROOT/"reports/improvement_v5"
def package():
    selected=json.loads((BASE/"selection.json").read_text())
    final=json.loads((BASE/"final_output.json").read_text())
    output=Path(final["output"]);run=Path(final["run"]);version=selected["dataset"]
    ai=DEST/"AI_YOLO";DEST.mkdir(parents=True,exist_ok=True)
    if not DEST.resolve().is_relative_to(ROOT.resolve()) or DEST.is_symlink() or DEST.is_junction():raise ValueError("Unsafe delivery root")
    # Rebuild generated directories so older selections and regenerated snapshots cannot leak into the ZIP.
    for name in ("AI_YOLO","results","evaluation","training","licenses","provenance"):
        generated=DEST/name
        if generated.exists():
            if generated.resolve().parent!=DEST.resolve() or generated.is_symlink() or generated.is_junction():raise ValueError("Unsafe package destination")
            if any(p.is_symlink() or p.is_junction() for p in generated.rglob("*")):raise ValueError("Linked package member")
            shutil.rmtree(generated)
    for p in (ROOT/"scripts/segment").glob("*"):
        if p.is_file() and p.suffix in (".py",".ps1",".html"):
            copy(p,ai/"scripts/segment"/p.name)
    for name in ("run.ps1","DATA_SOURCES.md","HUONG_DAN_NANG_CAP.md","SEGMENTATION.md"):
        copy(ROOT/name,ai/name)
        if name.endswith(".md"):
            text=(ai/name).read_text(encoding="utf8").replace("reports/improvement_v5/summary.md","../evaluation/summary.md").replace("delivery/nguoi3_v5_20261217/BAT_DAU.md","../BAT_DAU.md")
            (ai/name).write_text(text,encoding="utf8")
    copy(Path(selected["weights"]),ai/"weights/best.pt")
    (ai/"weights/best.json").write_text(json.dumps(selected,indent=2),encoding="utf8")
    copy(ROOT/"runs/segment/uav_be5effc1a571_f678830a_20261217_201137/weights/best.pt",ai/"weights/baseline_v4.pt")
    copy(ROOT/"weights/baseline_v4.json",ai/"weights/baseline_v4.json")
    copy(ROOT/"weights/yolo26n-seg.pt",ai/"weights/yolo26n-seg.pt")
    for p in (ROOT/"dataset/segment/sources").rglob("*"):
        if p.is_file() and p.suffix in (".yaml",".csv",".txt",".png",".jpg"):
            copy(p,ai/"dataset/segment/sources"/p.relative_to(ROOT/"dataset/segment/sources"))
    for p in (ROOT/"dataset/audit_tif").rglob("*"):
        if p.is_file() and p.suffix in (".yaml",".txt",".png"):
            copy(p,ai/"dataset/audit_tif"/p.relative_to(ROOT/"dataset/audit_tif"))
    for p in (ROOT/"dataset/segment/versions"/version).glob("*"):
        if p.is_file() and p.suffix in (".csv",".json",".yaml"):
            copy(p,DEST/"provenance/dataset_snapshot"/p.name)
    # Build snapshot images on demand from sources, avoiding a duplicate image copy in the ZIP.
    qa=ROOT/"reports"/("review_"+version+".html")
    if qa.exists():
        text=qa.read_text(encoding="utf8")
        manifest=ROOT/"dataset/segment/versions"/version/"manifest.csv"
        from urllib.parse import quote
        with manifest.open(encoding="utf-8-sig") as fp:
            for row in csv.DictReader(fp):
                old="../dataset/segment/versions/"+version+"/images/"+row["split"]+"/"+row["image"]
                new="../dataset/segment/sources/"+row["source"]+"/"+row["original"]
                text=text.replace(quote(old),quote(new))
        (ai/"reports").mkdir(exist_ok=True)
        (ai/"reports/review.html").write_text(text,encoding="utf8")
    for p in output.rglob("*"):
        if p.is_file():copy(p,DEST/"results"/p.relative_to(output))
    for p in (BASE/"evaluation").rglob("*"):
        if p.is_file() and (p.suffix==".json" or p.name.endswith("_PR_curve.png") or p.name=="confusion_matrix_normalized.png"):
            copy(p,DEST/"evaluation"/p.relative_to(BASE/"evaluation"))
    for p in (BASE/"validation").rglob("metrics.json"):
        copy(p,DEST/"evaluation/validation"/p.relative_to(BASE/"validation"))
    for name in ("selection.json","validation_candidates.json","benchmark.json","calibration.json","cleanup_done.json","tests.log","summary.md","label_fidelity.json","label_fidelity.csv","portable_checks.json","test_integrity.json"):
        p=BASE/name
        if p.exists():copy(p,DEST/"evaluation"/p.name)
    for phase in (ROOT/"runs/segment").glob("v5_*"):
        for p in phase.iterdir():
            if p.is_file() and p.suffix in (".json",".yaml",".csv",".png"):
                copy(p,DEST/"training"/phase.name/p.name)
    for p in (ROOT/"reports/qa").glob("*.jpg"):
        if p.name.startswith(("floodnet_focus","tif_lawn","tif_roads")):
            copy(p,DEST/"evaluation/qa"/p.name)
    for name in ("floodnet","floodnet_focus","tif_lawn","tif_roads","tif_background","boruszyn"):
        copy(ROOT/"dataset/segment/sources"/name/"windows.csv",DEST/"provenance"/(name+"_windows.csv"))
    copy(ROOT/"dataset/external/floodnet/provenance.json",DEST/"provenance/floodnet_download.json")
    copy(ROOT.parent/"reference/odm_boruszyn_kap-master/README.md",DEST/"provenance/boruszyn_README.md")
    copy(ROOT.parent/"reference/odm_boruszyn_kap-master/boruszyn.png",DEST/"provenance/boruszyn.png")
    for name in ("ultralytics","torch","torchvision"):
        dist=md.distribution(name)
        for file in dist.files or []:
            relative=Path(str(file))
            if any(word in relative.name.lower() for word in ("license","copying","notice")):
                if relative.is_absolute() or ".." in relative.parts:raise ValueError(relative)
                p=Path(dist.locate_file(file))
                if p.is_file():copy(p,DEST/"licenses"/name/relative)
    names=("ultralytics","torch","torchvision","rasterio","numpy","pillow","pyproj","opencv-python","PyYAML","shapely","requests")
    deps={name:md.version(name) for name in names}
    (DEST/"requirements.txt").write_text("".join(f"{n}=={v}\n" for n,v in deps.items()),encoding="utf8")
    (DEST/"environment.json").write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),packages=deps),indent=2))
    meta=dict(model="YOLO26n-seg V5",dataset=version,selection=selected,source_sha256=final["source_sha256"],
              output_objects=json.loads((output/"metadata.json").read_text())["objects"],
              dataset_storage="One image copy in sources. run.ps1 -Action check regenerates the immutable snapshot.",
              original_tif_included=False,python_environment_included=False)
    (DEST/"delivery.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    print(DEST,flush=True)
    return DEST

def archive(dest):
    with (dest/"SHA256SUMS.csv").open("w",newline="",encoding="utf8") as fp:
        writer=csv.writer(fp);writer.writerow(["path","bytes","sha256"])
        for p in sorted(dest.rglob("*")):
            if p.is_file() and p.name!="SHA256SUMS.csv":
                writer.writerow([p.relative_to(dest).as_posix(),p.stat().st_size,sha(p)])
    zpath=dest.with_suffix(".zip")
    with ZipFile(zpath,"w",ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(dest.rglob("*")):
            if p.is_file():z.write(p,Path(dest.name)/p.relative_to(dest))
    with ZipFile(zpath) as z:
        bad=z.testzip()
        if bad:raise ValueError(bad)
    print(zpath,zpath.stat().st_size,sha(zpath),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--zip",action="store_true")
    a=p.parse_args()
    dest=package()
    if a.zip:
        from verify_package_v5 import check
        check(dest)
        archive(dest)
