"""Record project sizes before the requested cleanup. No files are removed."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PROJECT=ROOT.parent
def size(root):
    total=0
    for p in root.rglob("*"):
        if p.is_file() and not p.is_symlink():
            try: total+=p.stat().st_size
            except OSError: pass
    return total
rows=[]
for base in [PROJECT,ROOT,ROOT/"dataset",ROOT/"dataset/segment",ROOT/"dataset/external/floodnet",
             ROOT/"outputs/segment",ROOT/"reports",ROOT/"delivery"]:
    if not base.exists(): continue
    for p in base.iterdir():
        if p.is_symlink(): continue
        n=size(p) if p.is_dir() else p.stat().st_size
        rows.append(dict(path=p.relative_to(PROJECT).as_posix(),bytes=n,MiB=round(n/1048576,2)))
out=ROOT/"reports/improvement_v5"
out.mkdir(exist_ok=True)
(out/"inventory_before.json").write_text(json.dumps(rows,indent=2),encoding="utf8")
for r in rows: print(r["path"],r["MiB"])
