"""Build YOLO-seg proxy polygons from a selected, spatially separated FloodNet subset."""
import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path
import cv2
import numpy as np
import yaml
from PIL import Image
from pyproj import Geod
from shapely import make_valid
from shapely.geometry import Polygon
from datasets import SOURCES, NAMES, build
from fetch_floodnet import CACHE
from audit_tiles import degrees

# Groups fixed before training. All are from Train/Labeled/Non-Flooded of the challenge.
GROUPS = {
    "train":[6332,6348,6368,6393,6512,6535,6556,6564,6804,6832,6836,6838,6843,6860,
             6938,6960,6978,6982,7049,7078,7646,7650,7654,7901,7980,8068,8075,8086,
             8094,8146,8176,8775,8895,8911,8929,9036,9040,9050,9061,9066,9070,9080,
             9086,9106,9722],
    "val":[6646,6651,6656,8232,8322,9876,9925],
    "test":[6413,6421,6426,6430,6437,6465,8822,10811,10817]
}
# Discard paved yards/parking and private paths from road. Coarse sections of visible
# through-roads are kept on mixed scenes. Review rules assume 4000 x 3000 captures.
NO_ROAD={6938,6960,6978,6982,9050,9061,9066,9070,9080,9086,7646,7650,7654,9040,10817,8822,6564}
EXTRA={6332,6348,6535,6832,6836,6838,6843,6982,7646,7650,7980,8075,8094,8775,8911,
       9036,9040,9050,9066,9070,9093,9106,9722}
SIDE=576
cv2.setNumThreads(2)


def polygons(g):
    if g.is_empty:
        return
    if g.geom_type=="Polygon":
        yield g
    for sub in getattr(g,"geoms",()):
        yield from polygons(sub)


def convert(mask):
    lines=[]
    for idx,code in enumerate([2,7,6,4,9]):
        binary=(mask==code).astype("uint8")
        # Remove thin bridges on touching objects. This cannot recover true instance IDs.
        if idx<3:
            k=3 if idx==1 else 5
            binary=cv2.morphologyEx(binary,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
        contours,_=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area=cv2.contourArea(contour)
            if area < [350,60,280,450,650][idx]:
                continue
            pts=cv2.approxPolyDP(contour,1.1 if idx==1 else 2.2,True).reshape(-1,2)
            if len(pts)<3:
                continue
            for poly in polygons(make_valid(Polygon(pts)).simplify(.5)):
                if poly.area<50:
                    continue
                xy=np.asarray(poly.exterior.coords)[:-1].copy()
                xy[xy==SIDE-1]=SIDE
                normalized=np.round(xy/SIDE,7)
                if not Polygon(normalized).is_valid:
                    continue
                lines.append(str(idx)+" "+" ".join(f"{x:.7f}" for x in normalized.flat))
    return "\n".join(lines)+"\n"


def crops(key,mask):
    # Select one square by foreground coverage, plus a closer training crop on selected scenes.
    small=cv2.resize(mask,(200,150),interpolation=cv2.INTER_NEAREST)
    for dim in ([150,91] if key in EXTRA else [150]):
        def quality(v):
            x,y=v
            a=small[y:y+dim,x:x+dim]
            hist=np.bincount(a.ravel(),minlength=10)/a.size
            return (min(hist[7]*75,1.4)+min(hist[2]*4,1)+min(hist[4]*6,1.1)
                    +min(hist[6]*4,.6)+min(hist[9]*3,.65)-hist[5]-.8*hist[0]
                    -abs(x+dim/2-100)*.0005)
        x,y=max(((x,y) for x in range(0,201-dim,5) for y in range(0,151-dim,5)),key=quality)
        yield x*20,y*20,dim*20


def prepare(work):
    checks={Path(f["path"]).name:f["sha256"] for f in json.loads((CACHE/"provenance.json").read_text())["files"]}
    locations={}
    rows=[]
    work.mkdir()
    (work/"data.yaml").write_text(yaml.safe_dump({"names":NAMES,**{k:"images/"+k for k in GROUPS}}))
    for split,ids in GROUPS.items():
        images,labels=work/"images"/split,work/"labels"/split
        images.mkdir(parents=True)
        labels.mkdir(parents=True)
        for key in ids:
            image=CACHE/f"image/{key}.jpg"
            lab=CACHE/f"mask/{key}_lab.png"
            for p in [image,lab]:
                if hashlib.sha256(p.read_bytes()).hexdigest()!=checks[p.name]:
                    raise ValueError(f"Bad file {p}")
            with Image.open(image) as im:
                gps=im.getexif().get_ifd(34853)
                assert gps[1]=="N" and gps[3]=="W"
                locations[key]=(split,-degrees(gps[4]),degrees(gps[2]))
                assert im.size==(4000,3000)
                im.draft("RGB",(2000,1500))
                rgb=np.asarray(im.convert("RGB"))
            mask=cv2.imdecode(np.frombuffer(lab.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
            assert mask.shape==(3000,4000) and rgb.shape==(1500,2000,3)
            if key in NO_ROAD:
                mask[mask==4]=0
            if key==9036:
                mask[:2400][mask[:2400]==4]=0
            if key==10811:
                mask[:,:2820][mask[:,:2820]==4]=0
            for x,y,d in crops(key,mask):
                stem=f"f{key}_{d}"
                a=cv2.resize(rgb[y//2:(y+d)//2,x//2:(x+d)//2],(SIDE,SIDE),interpolation=cv2.INTER_AREA)
                m=cv2.resize(mask[y:y+d,x:x+d],(SIDE,SIDE),interpolation=cv2.INTER_NEAREST)
                txt=convert(m)
                if not txt.strip():
                    raise ValueError(stem)
                Image.fromarray(a).save(images/(stem+".jpg"),quality=96,subsampling=0)
                (labels/(stem+".txt")).write_text(txt,encoding="utf8")
                rows.append([stem,key,split,x,y,d,*locations[key][1:]])
    geod=Geod(ellps="WGS84")
    for a,b in [("train","val"),("train","test"),("val","test")]:
        closest=min((geod.inv(x,y,u,v)[2],i,j) for i,(s,x,y) in locations.items() if s==a
                    for j,(t,u,v) in locations.items() if t==b)
        print(a,b,"minimum camera distance, m",closest,flush=True)
        if closest[0]<300:
            raise ValueError("Review nearby photos")
    with (work/"windows.csv").open("w",newline="") as fp:
        w=csv.writer(fp)
        w.writerow(["tile","photo","split","x","y","side","camera_lon","camera_lat"])
        w.writerows(rows)


if __name__=="__main__":
    dest=SOURCES/"floodnet"
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-draft",action="store_true")
    args=parser.parse_args()
    if dest.exists() and not args.archive_draft:
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=SOURCES,prefix=".staging_") as tmp:
        work=Path(tmp)/"floodnet"
        prepare(work)
        archive=CACHE/"draft_052d4e7268a3"
        if dest.exists():
            if archive.exists() or dest.resolve().parent!=SOURCES.resolve() or dest.is_symlink():
                raise ValueError("Unsafe location or draft exists")
            dest.rename(archive)
        try:
            build(candidate=work)
            work.rename(dest)
        except Exception:
            if not dest.exists() and args.archive_draft and archive.exists():
                archive.rename(dest)
            raise
