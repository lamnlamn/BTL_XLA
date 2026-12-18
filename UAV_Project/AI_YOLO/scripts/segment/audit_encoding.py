"""Audit fidelity of FloodNet polygon conversion against its original semantic masks."""
import csv,json,argparse
from pathlib import Path
from PIL import Image
import cv2
import numpy as np
from datasets import ROOT, SOURCES, NAMES
from fetch_floodnet import CACHE

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",default="floodnet")
    parser.add_argument("--output",type=Path,default=ROOT/"reports/label_encoding")
    args=parser.parse_args()
    totals=np.zeros((5,4),np.int64)
    records=[]
    with (SOURCES/args.source/"windows.csv").open() as f:
        windows=list(csv.DictReader(f))
    for r in windows:
        lab=CACHE/"mask"/(r["photo"]+"_lab.png")
        mask=cv2.imdecode(np.frombuffer(lab.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
        x,y,d=map(int,[r["x"],r["y"],r["side"]])
        images=list((SOURCES/args.source/"images"/r["split"]).glob(r["tile"]+".*"))
        if len(images)!=1:raise ValueError(r["tile"])
        with Image.open(images[0]) as im:side,height=im.size
        if side!=height:raise ValueError("Expected square semantic tiles")
        mask=cv2.resize(mask[y:y+d,x:x+d],(side,side),interpolation=cv2.INTER_NEAREST)
        out=np.zeros((5,side,side),np.uint8)
        for line in (SOURCES/args.source/"labels"/r["split"]/(r["tile"]+".txt")).read_text().splitlines():
            cls,*xy=line.split()
            points=np.round(np.array(xy,float).reshape(-1,2)*side).astype(np.int32)
            cv2.fillPoly(out[int(cls)],[points],1)
        for cls,code in enumerate([2,7,6,4,9]):
            gt=mask==code
            tp=int(np.count_nonzero(out[cls]&gt))
            pred=int(out[cls].sum())
            ref=int(gt.sum())
            incompatible=int(np.count_nonzero((out[cls]>0)&np.isin(mask,[c for c in [2,7,6,4,9] if c!=code])))
            totals[cls]+=[tp,pred,ref,incompatible]
            records.append(dict(tile=r["tile"],split=r["split"],category=NAMES[cls],
                                true_pixels=tp,polygon_pixels=pred,original_pixels=ref,
                                other_foreground_pixels=incompatible))
    result={n:dict(precision=float(tp/max(p,1)),recall=float(tp/max(g,1)),
                    iou=float(tp/max(p+g-tp,1)),other_foreground_pixels=int(other),polygon_pixels=int(p))
            for n,(tp,p,g,other) in zip(NAMES,totals)}
    # Road remapping intentionally deletes non-road pavement, so raw road recall is not a quality score.
    result["note"]="Compared to original mask before reviewed road remapping. Semantic IDs are not instance IDs."
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.with_suffix(".json").write_text(json.dumps(result,indent=2),encoding="utf8")
    with args.output.with_suffix(".csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
    print(result)
if __name__=="__main__":
    main()
