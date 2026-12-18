"""Inspect additional road regions outside every existing TIF evaluation window."""
import re
import numpy as np,rasterio
from rasterio.windows import Window
from shapely.geometry import box
from PIL import Image
from datasets import ROOT,SOURCES
OUT=ROOT/"reports/improvement_v5/road_candidates"
OUT.mkdir(parents=True,exist_ok=True)
held=[]
for directory in (SOURCES/"tif_sample/images/test",ROOT/"dataset/audit_tif/images/test"):
    for p in directory.glob("*.png"):
        x,y=map(int,re.search(r"x(\d+)_y(\d+)",p.stem).groups());held.append(box(x,y,x+640,y+640))
WINDOWS=[("road_train",1024,6500,640,320),("road_val",1150,1150,500,144)]
with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
    for name,x,y,w,h in WINDOWS:
        g=box(x,y,x+w,y+h)
        distance=min(g.distance(p) for p in held)
        print(name,"nearest diagnostic window",distance)
        assert distance>=160
        win=Window(x,y,w,h);assert src.dataset_mask(window=win).min()>0
        Image.fromarray(np.moveaxis(src.read([1,2,3],window=win),0,-1)).save(OUT/(name+".png"))
