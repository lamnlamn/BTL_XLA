"""Inspect available target regions without touching any existing labeled evaluation windows."""
import re
import numpy as np
import rasterio
from rasterio.windows import Window
from shapely.geometry import box
from PIL import Image,ImageDraw
from datasets import ROOT,SOURCES
OUT=ROOT/"reports/improvement_v5/candidates"
OUT.mkdir(exist_ok=True,parents=True)
held=[]
for base in [SOURCES/"tif_sample/images/test",ROOT/"dataset/audit_tif/images/test"]:
    for p in base.glob("*.png"):
        x,y=map(int,re.search(r"x(\d+)_y(\d+)",p.stem).groups())
        held.append(box(x,y,x+640,y+640).buffer(160,join_style=2))
held.append(box(2800,6000,3440,6640).buffer(160,join_style=2))
choices=[]
with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
    for y in list(range(0,1150,160))+list(range(3600,4900,160)):
        for x in range(1600,3500,160):
            geometry=box(x,y,x+320,y+320)
            if any(geometry.intersects(g) for g in held):continue
            if any(geometry.intersection(g).area>10000 for _,_,g in choices):continue
            win=Window(x,y,320,320)
            if src.dataset_mask(window=win).min()==0:continue
            choices.append((x,y,geometry))
    page=Image.new("RGB",(6*256,((len(choices)+5)//6)*280),"#19252a")
    for i,(x,y,g) in enumerate(choices):
        a=np.moveaxis(src.read([1,2,3],window=Window(x,y,320,320)),0,-1)
        p=OUT/f"p{i:02d}_x{x}_y{y}.png"
        Image.fromarray(a).save(p)
        page.paste(Image.fromarray(a).resize((256,256)),(i%6*256,i//6*280))
        ImageDraw.Draw(page).text((i%6*256+4,i//6*280+258),p.stem,fill="white",font_size=13)
    page.save(OUT.parent/"candidates.jpg",quality=95)
    print(len(choices))
