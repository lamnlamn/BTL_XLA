"""Build an explicit cleanup plan. Protected shared project directories are never candidates."""
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def size(p):
    return sum(x.stat().st_size for x in p.rglob("*") if x.is_file() and not x.is_symlink()) if p.is_dir() else p.stat().st_size
paths=[
("dataset/external/floodnet/draft_052d4e7268a3","Unused draft dataset"),
("dataset/target_candidates","Exploratory crops, fully reproducible from source TIF"),
("dataset/segment/versions/052d4e7268a3","Untrained draft snapshot"),
("dataset/segment/versions/dba4bbd472ac","Intermediate V5 snapshot, no training run used it"),
("reports/docx_render","Old V4 document render previews"),
("reports/original_render","Failed original-document render workspace"),
("reports/package_smoke.tif","Reproducible V4 smoke fixture"),
("reports/qa/package_smoke_predictions","V4 smoke outputs"),
("reports/viewer_check.js","Temporary extracted JavaScript for syntax checking"),
("reports/qa/a08_x3740_y1450.png","Rejected ambiguous diagnostic crop"),
("reports/qa/target_candidates.jpg","Superseded candidate contact sheet")
]
used=set()
with (ROOT/"dataset/segment/sources/floodnet/windows.csv").open() as fp:
    used={r["photo"] for r in csv.DictReader(fp)}
for image in (ROOT/"dataset/external/floodnet/image").glob("*.jpg"):
    if image.stem not in used:
        paths.append((image.relative_to(ROOT).as_posix(),"Downloaded FloodNet photograph excluded from all train/val/test sources"))
for f in (ROOT/"dataset").rglob("*.cache"):
    paths.append((f.relative_to(ROOT).as_posix(),"Regenerable Ultralytics label cache"))
rows=[]
for rel,reason in paths:
    p=ROOT/rel
    if not p.exists():continue
    if not p.resolve().is_relative_to(ROOT.resolve()) or p.is_symlink() or p.is_junction():
        raise ValueError("Unsafe cleanup path")
    rows.append(dict(relative=rel,path=str(p.resolve()),bytes=size(p),reason=reason))
info=dict(scope=str(ROOT.resolve()),bytes=sum(r["bytes"] for r in rows),items=rows,
          protected=["UAV_Project/raw_images","UAV_Project/outputs","UAV_Project/WebODM","UAV_Project/reference",
                     "UAV_Project/.venv","AI_YOLO/.venv","AI_YOLO/dataset/segment/sources",
                     "trained checkpoints and their evaluation records"])
out=ROOT/"reports/improvement_v5/cleanup_plan.json"
out.write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding="utf8")
print(len(rows),"items",round(info["bytes"]/1048576,1),"MiB",out)
if __name__=="__main__":
    pass
