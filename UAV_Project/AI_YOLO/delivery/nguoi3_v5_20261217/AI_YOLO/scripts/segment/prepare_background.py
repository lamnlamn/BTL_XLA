"""Add reviewed background examples outside the existing diagnostic windows."""
import csv,re,hashlib,json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.windows import Window
from PIL import Image
from shapely.geometry import box
import yaml
from datasets import ROOT, SOURCES, NAMES, build
# Sparse wild scrub is background under the project's narrow grass definition.
WINDOWS=[
 ("bare_tilled","train",400,1600,260,640),
 ("private_path","train",4000,1600,640,640),
 ("scrub_east","train",3600,3200,640,640),
 ("scrub_south","train",3600,5200,640,640),
 ("scrub_west","train",2000,6000,640,640),
 ("scrub_end","train",3600,6000,640,640),
 ("scrub_val","val",2800,6000,640,640)]
def main():
    held=[]
    for base in [SOURCES/"tif_sample/images/test",ROOT/"dataset/audit_tif/images/test"]:
        for f in base.glob("*.png"):
            x,y=map(int,re.search(r"x(\d+)_y(\d+)",f.stem).groups())
            held.append(box(x,y,x+640,y+640))
    srcdir=SOURCES/"tif_background"
    srcdir.mkdir(exist_ok=False)
    rows=[]
    try:
        with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
            for name,split,x,y,w,h in WINDOWS:
                geometry=box(x,y,x+w,y+h)
                assert all(geometry.distance(g)>=160-1e-8 for g in held)
                assert all(geometry.distance(box(u,v,u+a,v+b))>=160-1e-8
                           for _,other,u,v,a,b in WINDOWS if other!=split)
                win=Window(x,y,w,h)
                assert src.dataset_mask(window=win).min()>0
                image=srcdir/"images"/split/(f"{name}_x{x}_y{y}.png")
                label=srcdir/"labels"/split/(image.stem+".txt")
                image.parent.mkdir(parents=True,exist_ok=True)
                label.parent.mkdir(parents=True,exist_ok=True)
                Image.fromarray(np.moveaxis(src.read([1,2,3],window=win),0,-1)).save(image)
                label.write_text("",encoding="utf8")
                rows.append(dict(name=name,split=split,x=x,y=y,width=w,height=h,review="Reviewed as background. Narrow grass definition excludes wild scrub. Private path excluded from road."))
        (srcdir/"data.yaml").write_text(yaml.safe_dump(dict(names=NAMES,train="images/train",val="images/val")))
        with (srcdir/"windows.csv").open("w",newline="",encoding="utf8") as fp:
            w=csv.DictWriter(fp,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        build()
    except Exception:
        (srcdir/"INCOMPLETE.txt").write_text("Preparation failed. Check output before use.")
        raise
if __name__=="__main__":
    main()
