"""Add reviewed scale-focused crops and target lawn labels without changing fixed test sets."""
import csv,json,re,tempfile,hashlib,shutil
from pathlib import Path
import cv2,numpy as np,yaml,rasterio
from rasterio.windows import Window
from rasterio.features import shapes
from PIL import Image
from shapely.geometry import shape,Polygon,LineString,box
from shapely.ops import nearest_points
from shapely import make_valid
from datasets import ROOT,SOURCES,NAMES,build,parse_label
from prepare_floodnet import GROUPS,NO_ROAD
from fetch_floodnet import CACHE

SIDE=640
def parts(g):
    if g.geom_type=="Polygon":
        if not g.is_empty: yield g
    else:
        for item in getattr(g,"geoms",()):yield from parts(item)
def no_holes(g):
    pending=[g]
    for _ in range(100):
        if not pending: return
        poly=pending.pop()
        if not poly.interiors:
            yield poly
            continue
        ring=poly.interiors[0]
        a,b=nearest_points(Polygon(ring).exterior,poly.exterior)
        slit=LineString([a,b]).buffer(.18,cap_style=3)
        result=make_valid(poly.difference(slit))
        if sum(len(p.interiors) for p in parts(result))>=len(poly.interiors):
            raise ValueError("Could not open polygon hole")
        pending.extend(parts(result))
    raise ValueError("Too many holes")

def convert(mask):
    lines=[]
    for idx,code in enumerate([2,7,6,4,9]):
        binary=mask==code
        for geo,_ in shapes(binary.astype("uint8"),mask=binary):
            geometry=make_valid(shape(geo)).simplify(.65,preserve_topology=True)
            for poly in parts(geometry):
                if poly.area<[250,25,200,300,400][idx]:continue
                for item in no_holes(poly):
                    if item.area<20:continue
                    coords=np.asarray(item.exterior.coords)[:-1]/mask.shape[0]
                    coords=np.clip(coords,0,1)
                    lines.append(str(idx)+" "+" ".join(f"{v:.8f}" for v in coords.flat))
    return "\n".join(lines)+"\n"

def save(folder,split,name,im,txt):
    img=folder/"images"/split/(name+".png")
    lab=folder/"labels"/split/(name+".txt")
    img.parent.mkdir(parents=True,exist_ok=True);lab.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(im).save(img)
    lab.write_text(txt,encoding="utf8");parse_label(lab,range(5))

def mask_for(key):
    p=CACHE/"mask"/f"{key}_lab.png"
    mask=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
    if key in NO_ROAD:mask[mask==4]=0
    if key==9036:mask[:2400][mask[:2400]==4]=0
    return mask

def prepare_flood(dest):
    dest.mkdir()
    (dest/"data.yaml").write_text(yaml.safe_dump(dict(names=NAMES,train="images/train")))
    records=[]
    for key in GROUPS["train"]:
        with Image.open(CACHE/"image"/f"{key}.jpg") as im:
            im.draft("RGB",(2000,1500));rgb=np.asarray(im.convert("RGB"))
        mask=mask_for(key)
        candidates=[]
        for code,count in [(2,2),(4,1),(9,1 if key%3==0 else 0)]:
            binary=cv2.resize((mask==code).astype("uint8"),(1000,750),interpolation=cv2.INTER_NEAREST)
            n,comp,stats,centres=cv2.connectedComponentsWithStats(binary)
            for j in sorted(range(1,n),key=lambda i:stats[i,4],reverse=True)[:count]:
                if stats[j,4]<1200:continue
                left,top,w,h,area=stats[j]
                side=int(np.clip(max(w,h)*4*(1.5 if code==2 else 1.1),1040,1900))
                if code in (4,9):side=1500
                cx,cy=centres[j]*4
                x=int(np.clip(cx-side/2,0,4000-side))//2*2
                y=int(np.clip(cy-side/2,0,3000-side))//2*2
                side=side//2*2
                if any(abs(x-u)<120 and abs(y-v)<120 and abs(side-d)<250 for u,v,d,_ in candidates):continue
                candidates.append((x,y,side,code))
        for n,(x,y,side,code) in enumerate(candidates):
            a=cv2.resize(rgb[y//2:(y+side)//2,x//2:(x+side)//2],(SIDE,SIDE),interpolation=cv2.INTER_AREA)
            m=cv2.resize(mask[y:y+side,x:x+side],(SIDE,SIDE),interpolation=cv2.INTER_NEAREST)
            name=f"photo{key}_focus{code}_{n}"
            save(dest,"train",name,a,convert(m))
            records.append(dict(tile=name,photo=key,x=x,y=y,side=side,focus_class=code,
                                split="train",note="Same source split as V4; hole-preserving polygon conversion"))
    with (dest/"windows.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=records[0]);w.writeheader();w.writerows(records)
    return records

# Polygon coordinates on 320px target previews. Shadows remain part of the visible lawn.
TARGETS={
 "lawn_north_a":("train",3040,160,320,320,[
  (4,[0,0,240,0,225,68,230,133,222,198,213,263,227,320,118,320,110,284,63,271,60,213,44,156,0,106]),
  (2,[0,106,43,128,54,173,73,203,65,252,103,274,120,320,0,320])]),
 "lawn_north_b":("train",3360,160,320,320,[
  (4,[0,0,159,0,151,75,144,130,130,201,111,217,100,243,52,245,31,209,30,177,0,198]),
  (2,[72,153,102,154,119,172,115,198,101,216,77,219,59,195,61,175]),
  (2,[0,230,35,211,64,233,111,223,163,248,190,281,178,320,0,320])]),
 "shadow_ground":("train",2080,3920,320,220,[]),
 "lawn_south_a":("val",2720,4400,320,320,[
  (4,[96,24,180,23,224,35,294,54,320,72,320,320,72,320,81,267,76,194,70,166,83,116,76,68]),
  (2,[0,0,36,0,58,30,68,78,88,124,72,152,83,202,64,235,79,288,60,320,0,320]),
  (2,[43,0,181,0,250,11,317,39,320,69,283,49,233,42,190,28,116,26,82,12])]),
 "lawn_south_b":("val",3040,4400,320,320,[
  (4,[0,89,50,100,93,118,118,159,122,197,106,231,122,274,128,320,0,320]),
  (2,[0,0,320,0,320,88,274,107,252,136,222,134,190,157,174,130,133,146,96,124,87,104,42,103,0,88]),
  (2,[221,145,262,114,299,142,320,194,320,320,211,320,191,274,204,227])])
}
def prepare_target(dest):
    dest.mkdir()
    (dest/"data.yaml").write_text(yaml.safe_dump(dict(names=NAMES,train="images/train",val="images/val")))
    held=[]
    for base in [SOURCES/"tif_sample/images/test",ROOT/"dataset/audit_tif/images/test"]:
        for p in base.glob("*.png"):
            x,y=map(int,re.search(r"x(\d+)_y(\d+)",p.stem).groups())
            held.append(box(x,y,x+640,y+640))
    records=[]
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        for name,(split,x,y,w,h,labels) in TARGETS.items():
            g=box(x,y,x+w,y+h)
            assert all(g.distance(z)>=160 for z in held)
            assert all(g.distance(box(u,v,u+a,v+b))>=160 for s,u,v,a,b,_ in TARGETS.values() if s!=split)
            window=Window(x,y,w,h)
            assert src.dataset_mask(window=window).min()>0
            a=np.moveaxis(src.read([1,2,3],window=window),0,-1)
            txt="".join(str(c)+" "+" ".join(f"{v/(w if i%2==0 else h):.8f}" for i,v in enumerate(coords))+"\n" for c,coords in labels)
            save(dest,split,name,a,txt)
            records.append(dict(tile=name,split=split,x=x,y=y,width=w,height=h,labels="Visually traced. Lawn includes cast shadows. Private bare yard is background."))
    with (dest/"windows.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)

def main():
    for name,prepare in [("floodnet_focus",prepare_flood),("tif_lawn",prepare_target)]:
        if (SOURCES/name).exists():raise FileExistsError(name)
        with tempfile.TemporaryDirectory(prefix=".preparing_",dir=SOURCES) as temp:
            staged=Path(temp)/name
            prepare(staged)
            build(candidate=staged)
            staged.rename(SOURCES/name)
    print("Final",build())
if __name__=="__main__":
    main()
