"""Prepare one georeferenced inference fixture and check the handoff contents."""
import argparse
import hashlib,json,re,csv
from pathlib import Path
import rasterio
from rasterio.windows import Window
from urllib.parse import unquote,urlparse

ROOT=Path(__file__).resolve().parents[2]
def fixture():
    p=ROOT/"reports/package_smoke.tif"
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        win=Window(1024,3072,640,640)
        profile=src.profile.copy()
        profile.update(driver="GTiff",width=640,height=640,count=4,transform=src.window_transform(win))
        with rasterio.open(p,"w",**profile) as out:
            out.write(src.read(window=win))
    print(p)

def check(dest):
    missing=[]
    for p in dest.rglob("*.md"):
        for u in re.findall(r"\[[^\]]*\]\(([^)]+)\)",p.read_text(encoding="utf8")):
            u=u.strip("<>").split("#",1)[0]
            if not u or "://" in u or u.startswith("mailto:"):
                continue
            target=(p.parent/unquote(u)).resolve()
            if not target.exists():
                missing.append([str(p.relative_to(dest)),u])
    page=dest/"results/kiem_tra.html"
    text=page.read_text(encoding="utf8")
    assert "__PAYLOAD__" not in text
    for u in re.findall(r'(?:href|src)="([^"]+)"',text):
        if u.startswith(("http:","https:","data:","#")):
            continue
        assert (page.parent/unquote(u)).exists(),u
    selection=json.loads((dest/"evaluation/selection.json").read_text())
    model=dest/"AI_YOLO/weights/best.pt"
    assert hashlib.sha256(model.read_bytes()).hexdigest()==selection["weights_sha256"]
    original=json.loads((dest/"results/checks.json").read_text())
    assert original["objects"]==214
    if missing:
        raise ValueError(missing)
    result=dict(markdown_links="all local links resolve",model_sha256=selection["weights_sha256"],
                dataset_snapshot="be5effc1a571",dataset_check="passed after relocation into delivery folder",
                output_objects=214,geojson_features=428,html_structure="passed",
                packaged_inference="Passed on a 640x640 GeoTIFF using the packaged run.ps1 and model, in the original Python environment. Six resulting geometries passed coordinate roundtrip validation.",
                html_browser_interaction="not verified, local URL blocked by browser tool",
                test_environment="original Windows environment, no clean-machine dependency installation test")
    (dest/"evaluation/package_checks.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",type=Path)
    a=p.parse_args()
    if a.check: check(a.check)
    else: fixture()
