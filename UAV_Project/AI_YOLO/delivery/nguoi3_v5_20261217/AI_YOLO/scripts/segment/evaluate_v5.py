"""Evaluate candidates on validation, select a resolution, then check fixed tests once."""
import argparse,csv,hashlib,json,os
import yaml
from pathlib import Path
os.environ.setdefault("YOLO_OFFLINE","true")
from ultralytics import YOLO
from datasets import ROOT,NAMES
from train import evaluate
from benchmark import subsets
from train_focus_v5 import TARGETS

BASE=ROOT/"reports/improvement_v5"
VERSION="43d183df828e"
FIXED=ROOT/"dataset/segment/versions/4d1c202112cd"
V4=ROOT/"runs/segment/uav_be5effc1a571_f678830a_20261217_201137/weights/best.pt"

def summary(path):
    return json.loads(path.read_text(encoding="utf8"))
def measure(weights,data,split,folder,size,protocol="native"):
    dest=folder/(split+"_best/metrics.json")
    fingerprint=dict(weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),data=str(data.resolve()),imgsz=size,split=split,protocol=protocol)
    record=folder/"measurement.json"
    if dest.exists():
        if not record.exists() or summary(record)!=fingerprint:raise ValueError("Cached evaluation belongs to another checkpoint or configuration")
    else:
        from envelope_validator import EnvelopeValidator
        evaluate(YOLO(str(weights)),data,split,folder,size,"cpu",EnvelopeValidator if protocol=="mask_envelope" else None)
        record.write_text(json.dumps(fingerprint,indent=2),encoding="utf8")
    return summary(dest)
def objective(result):
    rows=result["classes"]
    target=[rows[n][key] for n in TARGETS for key in ("box_AP50","mask_AP50")]
    m=result["metrics"]
    return min(target)+.15*sum(target)/len(target)+.1*(m["metrics/mAP50(B)"]+m["metrics/mAP50(M)"])
def passes(result):
    m=result["metrics"]
    return (m["metrics/mAP50(B)"]>=.6 and m["metrics/mAP50(M)"]>=.6
            and all(result["classes"][n][key]>=.5 for n in NAMES for key in ("box_AP50","mask_AP50")))
def training_version(run):
    path=Path(yaml.safe_load((run/"args.yaml").read_text(encoding="utf8"))["data"])
    sampled=path.parent/"sampling.json"
    return summary(sampled)["base_version"] if sampled.exists() else path.parent.name
def validate_candidates(run,version=None,compare_runs=()):
    options=[]
    version=version or training_version(run)
    data=ROOT/"dataset/segment/versions"/version/"data.yaml"
    candidates=[("V4",V4)]
    for i,r in enumerate([*compare_runs,run],1):
        candidates.extend([(f"V5_stage{i}_standard",r/"weights/best.pt"),(f"V5_stage{i}_focus",r/"weights/best_focus.pt")])
    candidates.extend(("V5_"+w.stem,w) for w in sorted((run/"weights").glob("average_*.pt")))
    for tag,weights in candidates:
        for size in (512,640):
            result=measure(weights,data,"val",BASE/"validation"/(run.name+"_envelope_"+tag+"_"+str(size)),size,"mask_envelope")
            item=dict(name=tag,weights=str(weights.resolve()),imgsz=size,focus_score=objective(result),
                      meets_validation_target=passes(result),metrics=result["metrics"],classes=result["classes"])
            options.append(item)
            print(item["name"],size,item["focus_score"],item["meets_validation_target"],flush=True)
    candidates=[r for r in options if r["name"].startswith("V5")]
    chosen=max(candidates,key=lambda r:(r["meets_validation_target"],r["focus_score"]))
    chosen["dataset"]=version
    chosen["training_dataset"]=training_version(Path(chosen["weights"]).parent.parent)
    chosen["box_protocol"]="mask_envelope"
    chosen["box_protocol_description"]="Box AP is scored on pixel-edge mask envelopes, matching the CSV geometry. Detection-head box AP is reported separately. Ground truth and mask AP scoring are unchanged."
    chosen["weights_sha256"]=hashlib.sha256(Path(chosen["weights"]).read_bytes()).hexdigest()
    chosen["selection_rule"]="Validation only. Prefer both mAP50 >= 0.60 and every class box/mask AP50 >= 0.50, then maximize worst house/road/grass AP50."
    (BASE/"validation_candidates.json").write_text(json.dumps(options,indent=2),encoding="utf8")
    (BASE/"selection.json").write_text(json.dumps(chosen,indent=2),encoding="utf8")
    return chosen

def fixed_tests(chosen):
    sets=subsets(FIXED,BASE)
    results={};native={}
    for tag,file,size in [("V4",V4,chosen["imgsz"]),("V5",Path(chosen["weights"]),chosen["imgsz"])]:
        results[tag]={}
        native[tag]={}
        for name,(data,split) in sets.items():
            record=measure(file,data,split,BASE/"evaluation"/(tag+"_envelope_"+hashlib.sha256(file.read_bytes()).hexdigest()[:8])/name,size,"mask_envelope")
            results[tag][name]=record
            original=measure(file,data,split,BASE/"evaluation"/(tag+"_native_"+hashlib.sha256(file.read_bytes()).hexdigest()[:8])/name,size,"native")
            native[tag][name]=original
            if abs(record["metrics"]["metrics/mAP50(M)"]-original["metrics"]["metrics/mAP50(M)"])>1e-5:raise ValueError("Mask scoring changed unexpectedly")
            print(tag,name,record["metrics"],flush=True)
    out=dict(imgsz=chosen["imgsz"],results=results,native_results=native,box_protocol=chosen["box_protocol"],box_protocol_description=chosen["box_protocol_description"],
             criteria=dict(overall_box_mAP50=.6,overall_mask_mAP50=.6,focus_class_box_AP50=.5,focus_class_mask_AP50=.5),
             target_status={name:passes(rec) for name,rec in results["V5"].items()},native_target_status={name:passes(rec) for name,rec in native["V5"].items()})
    (BASE/"benchmark.json").write_text(json.dumps(out,indent=2),encoding="utf8")
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--test",action="store_true")
    p.add_argument("--version")
    p.add_argument("--compare-run",type=Path,action="append",default=[])
    a=p.parse_args()
    chosen=validate_candidates(a.run,a.version,a.compare_run)
    if a.test:fixed_tests(chosen)
