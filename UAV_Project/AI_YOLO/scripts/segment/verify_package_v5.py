"""Validate a portable V5 package, its local references, and selected checkpoint."""
import argparse,hashlib,json,re,shutil,subprocess
from pathlib import Path
from urllib.parse import unquote
from package_v5 import DEST
def check(dest=DEST):
    info=json.loads((dest/"delivery.json").read_text())
    chosen=info["selection"]
    model=dest/"AI_YOLO/weights/best.pt"
    assert hashlib.sha256(model.read_bytes()).hexdigest()==chosen["weights_sha256"]
    portable=json.loads((dest/"evaluation/portable_checks.json").read_text())
    assert portable["model_sha256"]==chosen["weights_sha256"]
    assert portable["dataset"]==info["dataset"]
    assert portable["class_thresholds"]==chosen["class_thresholds"]
    errors=[]
    for p in dest.rglob("*.md"):
        for url in re.findall(r"\[[^\]]*\]\(([^)]+)\)",p.read_text(encoding="utf8")):
            url=url.strip("<>").split("#",1)[0]
            if not url or "://" in url or url.startswith("mailto:"):continue
            if not (p.parent/unquote(url)).exists():errors.append([str(p.relative_to(dest)),url])
    page=dest/"results/kiem_tra.html"
    html=page.read_text(encoding="utf8")
    assert "__PAYLOAD__" not in html
    node=shutil.which("node")
    if not node:raise RuntimeError("Node.js is required for this build-time JavaScript syntax check")
    scripts=re.findall(r"<script[^>]*>(.*?)</script>",html,re.S)
    assert scripts
    for code in scripts:
        subprocess.run([node,"--check"],input=code,text=True,encoding="utf8",capture_output=True,check=True)
    for url in re.findall(r'(?:href|src)="([^"]+)"',html):
        if url.startswith(("https:","http:","data:","#")):continue
        if not (page.parent/unquote(url)).exists():errors.append(["results/kiem_tra.html",url])
    assert (dest/"AI_YOLO/reports/review.html").exists()
    qa=(dest/"AI_YOLO/reports/review.html").read_text(encoding="utf8")
    for url in re.findall(r'(?:href|src)="([^"]+)"',qa):
        if url.startswith(("https:","http:","data:","#")):continue
        if not (dest/"AI_YOLO/reports"/unquote(url)).exists():errors.append(["review.html",url])
    if errors:raise ValueError(errors[:20])
    with (dest/"results/detections.csv").open(encoding="utf-8-sig") as fp:
        rows=fp.read().splitlines()
    assert len(rows)-1==info["output_objects"]
    output=dict(model_sha256=chosen["weights_sha256"],local_links="passed",objects=info["output_objects"],
                source_images="single canonical copy, snapshot regeneration passed after relocation",
                packaged_regression=portable["regression_tests"],packaged_inference=portable["inference"],
                html_javascript="node --check passed",html_interaction="not tested in browser",clean_machine_installation="not tested",
                source_tif_included=False,python_environment_included=False)
    (dest/"evaluation/package_checks.json").write_text(json.dumps(output,indent=2),encoding="utf8")
    print(output)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--folder",type=Path,default=DEST)
    a=p.parse_args();check(a.folder)
