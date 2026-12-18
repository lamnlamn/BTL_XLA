"""Compare fixed checkpoints at the same inference resolution, separately by test domain."""
import argparse
import csv
import hashlib
import json
import os
import shutil
from pathlib import Path

os.environ.setdefault("YOLO_OFFLINE","true")
import yaml
from ultralytics import YOLO
from datasets import ROOT, NAMES
from train import evaluate

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def subsets(version,base):
    """Use the exact same test labels as the immutable snapshot, no training paths."""
    sets={"val11":(version/"data.yaml","val"),"mixed16":(version/"data.yaml","test")}
    for source,name,count in [("floodnet","flood9",9),("tif_sample","tif7",7)]:
        out=base/"subsets"/name
        files=sorted((version/"images/test").glob(source+"__*"))
        if len(files)!=count:
            raise ValueError(f"{source} unexpected test split")
        for f in files:
            for side,src in (("images",f),("labels",version/"labels/test"/(f.stem+".txt"))):
                dest=out/side/"test"/src.name
                dest.parent.mkdir(exist_ok=True,parents=True)
                if not dest.exists():
                    shutil.copyfile(src,dest)
                if sha(dest)!=sha(src):
                    raise ValueError(dest)
        (out/"data.yaml").write_text(yaml.safe_dump({"names":NAMES,"train":"disabled",
                                              "val":"images/test","test":"images/test"}))
        sets[name]=(out/"data.yaml","test")
    sets["audit11"]=(ROOT/"dataset/audit_tif/data.yaml","test")
    return sets


def benchmark(weights,version,folder,imgsz=512,selected=None):
    folder.mkdir(parents=True,exist_ok=True)
    info={"sha256":sha(weights),"data":version.name,"imgsz":imgsz,"batch":4,"results":{}}
    model=YOLO(str(weights))
    if model.task!="segment" or model.names!=dict(enumerate(NAMES)):
        raise ValueError("Wrong checkpoint")
    for name,(data,split) in subsets(version,folder.parent).items():
        if selected and name not in selected:
            continue
        root=folder/name
        path=root/f"{split}_best"/"metrics.json"
        if path.exists():
            raise FileExistsError(path)
        evaluate(model,data,split,root,imgsz,"cpu")
        info["results"][name]=json.loads(path.read_text())
        print(name,info["results"][name]["metrics"],flush=True)
        (folder/"summary.json").write_text(json.dumps(info,indent=2),encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights",type=Path,required=True)
    p.add_argument("--version",default="4d1c202112cd")
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--imgsz",type=int,default=512)
    p.add_argument("--only",nargs="+",choices=["val11","mixed16","flood9","tif7","audit11"])
    a=p.parse_args()
    benchmark(a.weights.resolve(strict=True),ROOT/"dataset/segment/versions"/a.version,
              a.folder.resolve(),a.imgsz,a.only)
