"""Select using validation only, then freeze the final test comparison and TIF handoff."""
import json,subprocess,sys,hashlib,csv
from pathlib import Path
import os
os.environ.setdefault("YOLO_OFFLINE","true")
from ultralytics import YOLO
from datasets import ROOT
from train import evaluate
from verify_delivery import validate

BASE=ROOT/"reports/evaluation_4d1c202112cd"
V3=ROOT/"runs/segment/uav_4d1c202112cd_20261215_214443"
V4=ROOT/"runs/segment/uav_be5effc1a571_f678830a_20261217_201137"
VERSION="be5effc1a571"

def run(name,args,log):
    with (ROOT/"reports"/log).open("w",encoding="utf8") as fp:
        subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).with_name(name)),*map(str,args)],
                       check=True,stdout=fp,stderr=subprocess.STDOUT)

def main():
    with (V4/"results.csv").open() as fp:
        rows=list(csv.DictReader(fp))
    if int(rows[-1]["epoch"])!=20:
        raise ValueError("Adaptation has not finished")
    data=ROOT/"dataset/segment/versions"/VERSION/"data.yaml"
    scores={}
    for name,folder in [("V3",V3),("V4",V4)]:
        output=BASE/"selection_eval"/name
        target=output/"val_best/metrics.json"
        if not target.exists():
            evaluate(YOLO(str(folder/"weights/best.pt")),data,"val",output,512,"cpu")
        scores[name]=json.loads(target.read_text())["metrics"]["fitness"]
    # Combined box and mask mAP50-95 from Ultralytics. No test statistics in this decision.
    chosen=max(scores,key=scores.get)
    folder=V4 if chosen=="V4" else V3
    selected=folder/"weights/best.pt"
    selection=dict(chosen=chosen,run=str(folder),version=VERSION,
                   criterion="Highest Ultralytics fitness on the same 12 validation images at imgsz 512",
                   scores=scores,weights_sha256=hashlib.sha256(selected.read_bytes()).hexdigest(),
                   note="All 18 TIF diagnostic tiles remain outside training. Six background training tiles from the same TIF were added after inspecting V3 errors. TIF results are development diagnostics, not a blind independent benchmark.")
    (BASE/"selection.json").write_text(json.dumps(selection,indent=2),encoding="utf8")
    # V4 is measured on the exact original fixed split used for V2 and V3.
    if not (BASE/"V4/summary.json").exists():
        run("benchmark.py",["--weights",V4/"weights/best.pt","--folder",BASE/"V4"],"V4_benchmark.log")
    before=set((ROOT/"outputs/segment").iterdir())
    run("export_tif.py",["--weights",selected,"--viewer"],"export_final.log")
    added=set((ROOT/"outputs/segment").iterdir())-before
    if len(added)!=1:
        raise ValueError("Ambiguous export")
    output=added.pop()
    validate(output,ROOT.parent/"outputs/orthomosaic_cog.tif")
    run("inspect_map.py",[output,"--tag",chosen,"--previous",
                         ROOT/"outputs/segment/orthomosaic_cog_20261215_215259"],"pixel_final.log")
    (BASE/"final_output.json").write_text(json.dumps(dict(run=str(folder),version=VERSION,
        output=str(output),selection=str(BASE/"selection.json")),indent=2),encoding="utf8")
    print(selection,flush=True)
    print(output,flush=True)

if __name__=="__main__":
    main()
