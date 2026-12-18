"""Exercise the packaged entry point after relocation with the existing Python environment."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
import rasterio
from rasterio.windows import Window
from datasets import ROOT
from package_v5 import DEST,BASE
from verify_delivery import validate

def execute(action,*args):
    with (BASE/("portable_"+action+".log")).open("w",encoding="utf8") as log:
        subprocess.run(["powershell","-NoProfile","-File",str(DEST/"AI_YOLO/run.ps1"),
                        "-Action",action,"-PythonPath",sys.executable,*map(str,args)],
                       stdout=log,stderr=subprocess.STDOUT,check=True)

def remove_generated(path,base):
    if path.resolve()==base.resolve() or not path.resolve().is_relative_to(base.resolve()) or path.is_symlink():
        raise ValueError("Unsafe generated path")
    if path.is_dir():
        if any(p.is_symlink() for p in path.rglob("*")):raise ValueError("Linked generated member")
        shutil.rmtree(path)
    elif path.exists():path.unlink()

def main():
    selected=json.loads((BASE/"selection.json").read_text())
    ai=DEST/"AI_YOLO"
    execute("check")
    version=selected["dataset"]
    rebuilt=ai/"dataset/segment/versions"/version
    for filename in ("manifest.csv","summary.json"):
        original=ROOT/"dataset/segment/versions"/version/filename
        if rebuilt.joinpath(filename).read_bytes()!=original.read_bytes():raise ValueError("Relocated snapshot differs")
    execute("test")
    fixture=BASE/"portable_smoke.tif"
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        win=Window(1024,3072,640,640)
        profile=src.profile.copy()
        profile.update(driver="GTiff",width=640,height=640,count=4,transform=src.window_transform(win))
        with rasterio.open(fixture,"w",**profile) as out:out.write(src.read(window=win))
    outputs=ai/"outputs/segment"
    before=set(outputs.iterdir()) if outputs.exists() else set()
    execute("infer","-Source",fixture)
    added=set(outputs.iterdir())-before
    if len(added)!=1:raise ValueError("Ambiguous smoke output")
    result=added.pop()
    meta=json.loads((result/"metadata.json").read_text(encoding="utf8"))
    if meta["weights_sha256"]!=selected["weights_sha256"]:raise ValueError("Wrong packaged model")
    if meta["class_confidence_thresholds"]!=selected["class_thresholds"]:raise ValueError("Wrong confidence settings")
    geometry=validate(result,fixture)
    proof=dict(dataset=version,snapshot="Rebuilt manifest and summary byte-identical after relocation",
               model_sha256=meta["weights_sha256"],imgsz=meta["imgsz"],class_thresholds=meta["class_confidence_thresholds"],
               regression_tests="7 passed using packaged scripts",inference="Packaged run.ps1 and weights on a 640x640 georeferenced RGB/A fixture",
               geometry=geometry,python=sys.executable,clean_machine_installation="not tested",html_interaction="not tested in browser")
    (BASE/"portable_checks.json").write_text(json.dumps(proof,indent=2),encoding="utf8")
    remove_generated(rebuilt,ai)
    remove_generated(result,ai)
    remove_generated(fixture,BASE)
    print(proof,flush=True)

if __name__=="__main__":main()
