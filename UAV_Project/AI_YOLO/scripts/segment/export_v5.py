"""Export the frozen selected checkpoint and record reproducible delivery pointers."""
import json,subprocess,sys
from pathlib import Path
from datasets import ROOT
from verify_delivery import validate,sha
BASE=ROOT/"reports/improvement_v5"
def run(script,args,log):
    with (BASE/log).open("w",encoding="utf8") as fp:
        subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).with_name(script)),*map(str,args)],
                       check=True,stdout=fp,stderr=subprocess.STDOUT)
def main():
    selected=json.loads((BASE/"selection.json").read_text())
    before=set((ROOT/"outputs/segment").iterdir())
    weights=Path(selected["weights"])
    options=["--weights",weights,"--imgsz",selected["imgsz"],"--viewer"]
    if (BASE/"calibration.json").exists():options.extend(["--thresholds",BASE/"calibration.json"])
    run("export_tif.py",options,"export.log")
    added=set((ROOT/"outputs/segment").iterdir())-before
    if len(added)!=1:raise ValueError("Ambiguous output")
    folder=added.pop()
    source=ROOT.parent/"outputs/orthomosaic_cog.tif"
    validate(folder,source)
    run("inspect_map.py",[folder,"--tag","V5","--previous-tag","V4","--previous",
                         ROOT/"outputs/segment/orthomosaic_cog_20261217_203134"],"pixels.log")
    run_folder=weights.parent.parent
    out=dict(output=str(folder),run=str(run_folder),version=selected["dataset"],source_sha256=sha(source),
             weights_sha256=sha(weights),imgsz=selected["imgsz"])
    (BASE/"final_output.json").write_text(json.dumps(out,indent=2),encoding="utf8")
    print(out,flush=True)
if __name__=="__main__":main()
