"""Choose per-class operating thresholds using only the selected validation split."""
import json,os
from pathlib import Path
import numpy as np
os.environ.setdefault("YOLO_OFFLINE","true")
from ultralytics import YOLO
from datasets import ROOT,NAMES
BASE=ROOT/"reports/improvement_v5"
def main():
    selected=json.loads((BASE/"selection.json").read_text())
    data=ROOT/"dataset/segment/versions"/selected["dataset"]/"data.yaml"
    metrics=YOLO(selected["weights"]).val(data=str(data),split="val",imgsz=selected["imgsz"],batch=4,workers=0,
        device="cpu",plots=True,project=str(BASE/"calibration"),name="val",exist_ok=False,verbose=False)
    metric=metrics.seg
    x=np.asarray(metric.px)
    usable=np.flatnonzero((x>=.05)&(x<=.95))
    thresholds={n:.25 for n in NAMES}
    operating={}
    for j,c in enumerate(metric.ap_class_index):
        f=np.asarray(metric.f1_curve[j])
        k=int(usable[np.argmax(f[usable])])
        name=NAMES[int(c)]
        thresholds[name]=round(float(x[k]),6)
        operating[name]=dict(confidence=thresholds[name],precision=float(metric.p_curve[j][k]),
                             recall=float(metric.r_curve[j][k]),f1=float(f[k]))
    from calibrate_pixels_v5 import calibrate
    calibration=calibrate(selected)
    calibration["object_f1_thresholds"]=thresholds
    calibration["object_f1_operating_points"]=operating
    selected["class_thresholds"]=calibration["class_thresholds"]
    selected["threshold_selection"]=calibration["method"]
    (BASE/"selection.json").write_text(json.dumps(selected,indent=2),encoding="utf8")
    (BASE/"calibration.json").write_text(json.dumps(calibration,indent=2),encoding="utf8")
    print({k:calibration[k] for k in ("class_thresholds","validation_operating_points","method")},flush=True)
if __name__=="__main__":main()
