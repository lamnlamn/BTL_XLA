"""Find target training windows separated from all previously labeled diagnostic tiles."""
import re
import json
import numpy as np
import rasterio
from rasterio.windows import Window
from PIL import Image,ImageDraw
from shapely.geometry import box
from datasets import ROOT, SOURCES

def main():
    held=[]
    for base in [SOURCES/"tif_sample/images/test",ROOT/"dataset/audit_tif/images/test"]:
        for f in base.glob("*.png"):
            x,y=map(int,re.search(r"x(\d+)_y(\d+)",f.stem).groups())
            held.append(box(x,y,x+640,y+640).buffer(160,join_style=2))
    choices=[]
    output=ROOT/"dataset/target_candidates"
    output.mkdir(exist_ok=True)
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        for y in range(0,src.height-639,400):
            for x in range(0,src.width-639,400):
                win=box(x,y,x+640,y+640)
                if any(g.intersects(win) for g in held):
                    continue
                if src.dataset_mask(window=Window(x,y,640,640)).min()==0:
                    continue
                if any(win.intersection(g).area>10000 for _,_,g in choices):
                    continue
                choices.append((x,y,win))
        page=Image.new("RGB",(6*240,((len(choices)+5)//6)*264),"#19252a")
        for i,(x,y,_) in enumerate(choices):
            rgb=np.moveaxis(src.read([1,2,3],window=Window(x,y,640,640)),0,-1)
            name=f"c{i:02d}_x{x}_y{y}.png"
            Image.fromarray(rgb).save(output/name)
            page.paste(Image.fromarray(rgb).resize((240,240)),(i%6*240,i//6*264))
            ImageDraw.Draw(page).text((i%6*240+3,i//6*264+242),name,fill="white",font_size=13)
        page.save(ROOT/"reports/qa/target_candidates.jpg",quality=95)
        print(len(choices))
if __name__=="__main__":
    main()
