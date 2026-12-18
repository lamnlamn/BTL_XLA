"""Extra diagnostic tiles from the project GeoTIFF. Never include in training or validation."""
import re
import csv
from pathlib import Path
import yaml
import numpy as np
import rasterio
from rasterio.windows import Window
from PIL import Image
from datasets import ROOT, NAMES, SOURCES, parse_label
from audit_tiles import sheet

OUT=ROOT/"dataset/audit_tif"
SIDE=640
# Windows were chosen before V3 inference. Separate from all original test windows.
WINDOWS=[(1230,350),(1220,1460),(1408,2210),(1150,4120),(1090,5680),(1850,4620),
         (2220,380),(3740,1450),(80,3550),(3570,4100),(2688,2220),(2688,2860)]
# Coordinates measured on 400px previews. Only clearly visible crowns are traced.
# A08 has two paths whose status as public roads cannot be established from the crop.
AMBIGUOUS={8}
LABELS={
 1:[(3,[174,0,259,0,252,184,242,400,154,400,164,206]),
    (4,[0,0,98,0,89,170,82,309,75,400,0,400]),
    (4,[274,0,400,0,400,160,366,270,329,335,308,400,254,400]),
    (2,[400,137,400,400,315,400,322,326,351,266,380,245,386,162])],
 2:[(3,[151,0,233,0,226,201,217,400,137,400,144,168]),
    (4,[0,0,68,0,65,97,75,174,79,298,81,400,0,400]),
    (4,[246,0,320,0,322,49,369,74,400,63,400,93,271,89,241,70]),
    (4,[240,140,269,126,400,132,400,255,369,270,356,197,307,179,265,225,258,340,231,340]),
    (2,[358,36,37,38]),(2,[298,278,31,39]),(2,[349,257,19,18])],
 3:[(3,[18,0,96,0,92,213,80,400,2,400,11,203]),
    (1,[296,84,349,113,352,122,343,138,331,133,286,107]),
    (1,[374,137,400,147,400,179,370,167]),
    (2,[157,117,219,124,244,170,272,265,240,321,193,329,166,346,115,304,97,232,140,201])],
 4:[(3,[133,0,208,0,198,227,188,400,116,400,123,200]),
    (4,[0,0,62,0,48,302,39,400,0,400]),
    (4,[218,0,274,0,275,135,400,109,400,400,294,400,280,356,236,347,226,400,199,400]),
    (2,[382,384,17,16])],
 5:[(3,[130,0,199,0,193,200,184,400,111,400,118,201]),
    (4,[0,0,46,0,42,181,29,400,0,400]),
    (4,[214,0,265,0,257,40,333,94,400,128,400,172,283,181,266,400,197,400]),
    (2,[365,18,45,38]),(2,[375,85,42,46]),(2,[309,15,28,21])],
 6:[(0,[185,144,389,147,400,167,400,247,305,243,303,381,197,380,198,289,183,278,221,247,218,216,181,196]),
    (2,[75,66,37,29]),(2,[231,95,45,48]),
    (2,[0,159,77,187,144,146,187,168,183,206,225,224,212,252,184,271,198,319,132,348,53,324,0,302]),
    (2,[400,33,400,162,377,130,361,110,379,73]),
    (2,[306,310,356,273,400,288,400,400,312,400]),
    (4,[266,0,400,0,370,97,302,91,260,59])],
 7:[(4,[0,0,400,0,400,400,302,400,288,347,257,341,186,361,147,344,125,275,51,247,0,266]),
    (2,[0,266,55,242,116,266,150,332,119,400,0,400]),(2,[271,367,32,33]),
    (2,[347,319,21,20]),(2,[395,225,23,23]),(2,[170,377,30,27])],
 9:[(4,[332,0,400,0,400,400,308,400,317,201])],
 10:[],
 11:[(2,[166,0,281,0,237,39,148,34,135,9]),
     (2,[144,74,199,42,262,62,321,116,277,160,294,245,263,269,178,231,123,224,86,172]),
     (2,[0,148,58,147,101,206,70,271,0,275]),(2,[100,328,73,74]),
     (2,[193,235,64,49]),(2,[268,297,36,38]),(2,[237,366,44,48])],
 12:[(2,[70,14,43,32]),(2,[148,25,48,44]),(2,[167,115,48,46]),
     (2,[283,91,38,32]),(2,[370,62,40,39]),(2,[329,163,51,43]),
     (2,[213,262,42,46]),(2,[127,367,38,34]),(2,[388,355,40,39])]
}


def main():
    bounds=[]
    for f in sorted((SOURCES/"tif_sample/images/test").glob("*.png")):
        x,y=map(int,re.search(r"x(\d+)_y(\d+)",f.stem).groups())
        assert Image.open(f).size==(SIDE,SIDE)
        bounds.append((x,y))
    for x,y in WINDOWS:
        for u,v in bounds:
            if abs(x-u)<SIDE and abs(y-v)<SIDE:
                raise ValueError(f"Overlap {x,y} with {u,v}")
        bounds.append((x,y))
    dest=OUT/"images/test"
    labels=OUT/"labels/test"
    dest.mkdir(parents=True,exist_ok=True)
    labels.mkdir(parents=True,exist_ok=True)
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        for i,(x,y) in enumerate(WINDOWS,1):
            win=Window(x,y,SIDE,SIDE)
            name=f"a{i:02d}_x{x}_y{y}"
            a=np.moveaxis(src.read([1,2,3],window=win),0,-1)
            valid=src.dataset_mask(window=win)>0
            print(name,valid.mean())
            if valid.mean()<.998:
                raise ValueError("Choose another area")
            a[~valid]=255
            if i in AMBIGUOUS:
                continue
            Image.fromarray(a).save(dest/(name+".png"))
            if i in LABELS:
                rows=[]
                for cls,coords in LABELS[i]:
                    if cls==2 and len(coords)==4:
                        cx,cy,rx,ry=coords
                        angles=np.linspace(0,2*np.pi,16,endpoint=False)
                        coords=np.column_stack([cx+rx*np.cos(angles),cy+ry*np.sin(angles)]).flatten().clip(0,400)
                    rows.append(str(cls)+" "+" ".join(f"{v/400:.7f}" for v in coords))
                txt=labels/(name+".txt")
                txt.write_text("".join(row+"\n" for row in rows))
                parse_label(txt,range(5))
    if len(LABELS)+len(AMBIGUOUS)==len(WINDOWS):
        if {p.stem for p in dest.glob("*.png")}!={p.stem for p in labels.glob("*.txt")}:
            raise ValueError("Unexpected image in test folder")
        sheet(sorted(dest.glob("*.png")),"audit_labeled",400,3,True)
        (OUT/"data.yaml").write_text(yaml.safe_dump({"names":NAMES,"train":"disabled","val":"images/test","test":"images/test"}))
    else:
        page=Image.new("RGB",(1200,1600),"white")
        for i,f in enumerate(sorted(dest.glob("*.png"))):
            page.paste(Image.open(f).resize((400,400)),(i%3*400,i//3*400))
        page.save(ROOT/"reports/qa/audit_raw.jpg",quality=96)


if __name__=="__main__":
    main()
