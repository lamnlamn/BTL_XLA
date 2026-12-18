"""Check Python syntax and verify frozen test images/labels against the retained V4 artifacts."""
import ast,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"reports/improvement_v5"
def main():
    files=list((ROOT/"scripts/segment").glob("*.py"))
    for p in files:ast.parse(p.read_text(encoding="utf-8-sig"),filename=str(p))
    selected=json.loads((BASE/"selection.json").read_text())
    current=ROOT/"dataset/segment/versions"/selected["dataset"]
    previous=ROOT/"dataset/segment/versions/4d1c202112cd"
    checks=[]
    for kind in ("images","labels"):
        old=list((previous/kind/"test").glob("*"))
        assert len(old)==16
        assert {p.name for p in old}=={p.name for p in (current/kind/"test").glob("*")}
        for p in old:
            new=current/kind/"test"/p.name
            if p.read_bytes()!=new.read_bytes():raise ValueError("Frozen test file changed")
            checks.append(dict(path=str(new.relative_to(ROOT)),sha256=hashlib.sha256(new.read_bytes()).hexdigest()))
    prior=ROOT/"delivery/nguoi3_20261217/AI_YOLO/dataset/audit_tif"
    if prior.exists():
        for kind in ("images","labels"):
            old=list((prior/kind/"test").glob("*"))
            assert len(old)==11
            for p in old:
                new=ROOT/"dataset/audit_tif"/kind/"test"/p.name
                if p.read_bytes()!=new.read_bytes():raise ValueError("Audit test file changed")
                checks.append(dict(path=str(new.relative_to(ROOT)),sha256=hashlib.sha256(new.read_bytes()).hexdigest()))
    out=dict(python_scripts_parsed=len(files),unchanged_test_files=len(checks),files=checks)
    (BASE/"test_integrity.json").write_text(json.dumps(out,indent=2),encoding="utf8")
    print(out["python_scripts_parsed"],"scripts parsed",len(checks),"test files unchanged")
if __name__=="__main__":main()
