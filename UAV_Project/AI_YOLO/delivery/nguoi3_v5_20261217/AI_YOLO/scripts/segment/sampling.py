"""Portable source-level oversampling, with an immutable base dataset manifest."""
import csv,hashlib,json,os
from pathlib import Path
import yaml
def sampled_data(data,repetitions):
    if not repetitions:return data
    weights={}
    for item in repetitions:
        source,count=item.rsplit("=",1);count=int(count)
        if not 1<=count<=8:raise ValueError("Repeat count must be 1 through 8")
        weights[source]=count
    rows=list(csv.DictReader((data.parent/"manifest.csv").open(encoding="utf-8-sig")))
    available={r["source"] for r in rows if r["split"]=="train"}
    if set(weights)-available:raise ValueError("Unknown training source")
    signature=hashlib.sha256(json.dumps(weights,sort_keys=True).encode()).hexdigest()[:8]
    folder=data.parents[2]/"sampling"/(data.parent.name+"_"+signature)
    folder.mkdir(parents=True,exist_ok=True)
    lines=[]
    for row in rows:
        if row["split"]!="train":continue
        path=data.parent/"images/train"/row["image"]
        lines.extend(["./"+os.path.relpath(path,folder).replace("\\","/")]*weights.get(row["source"],1))
    (folder/"train.txt").write_text("\n".join(lines)+"\n",encoding="utf8")
    config=yaml.safe_load(data.read_text(encoding="utf8"))
    for split in ("val","test"):
        if split in config:config[split]=os.path.relpath(data.parent/config[split],folder).replace("\\","/")
    config["train"]="train.txt"
    (folder/"data.yaml").write_text(yaml.safe_dump(config,sort_keys=False),encoding="utf8")
    (folder/"sampling.json").write_text(json.dumps(dict(base_version=data.parent.name,repetitions=weights,training_draws=len(lines)),indent=2),encoding="utf8")
    return folder/"data.yaml"
