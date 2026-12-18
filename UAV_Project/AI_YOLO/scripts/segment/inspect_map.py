"""Measure tiled exports against reference pixels and generate an offline inspection page."""
import argparse
import csv
import json
import re
from pathlib import Path
import cv2
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import Affine
from PIL import Image
from pyproj import Transformer
from shapely import transform
from shapely.affinity import affine_transform
from shapely.geometry import shape,box
from datasets import ROOT, NAMES, SOURCES

VI=["Nhà","Xe","Tán cây","Đường","Cỏ"]
COLORS=["#ff556d","#34b5ff","#00ac74","#ffab21","#c9fa48"]


def repixel(src,folder):
    to_utm=Transformer.from_crs(4326,src.crs,always_xy=True)
    inv=~src.transform
    feats=json.loads((folder/"detections.geojson").read_text(encoding="utf8"))["features"]
    return [(f["properties"],affine_transform(transform(shape(f["geometry"]),to_utm.transform,interleaved=False),
                                             [inv.a,inv.b,inv.d,inv.e,inv.c,inv.f])) for f in feats]


def evaluate_map(rows):
    results=[]
    total=np.zeros((len(NAMES),3),dtype=np.int64)
    used=[]
    for name,base in [("tif7",SOURCES/"tif_sample"),("audit11",ROOT/"dataset/audit_tif"),("combined18",None)]:
        counts=np.zeros_like(total)
        if base is None:
            counts=total.copy()
        else:
            files=sorted((base/"labels/test").glob("*.txt"))
            assert len(files)==(7 if name=="tif7" else 11)
            for f in files:
                x,y=map(int,re.search(r"x(\d+)_y(\d+)",f.stem).groups())
                window=box(x,y,x+640,y+640)
                assert all(z.intersection(window).area==0 for z in used)
                used.append(window)
                ref=np.zeros((len(NAMES),640,640),np.uint8)
                for line in f.read_text().splitlines():
                    c,*points=line.split()
                    pts=np.array(points,float).reshape(-1,2)*640
                    cv2.fillPoly(ref[int(c)],[np.rint(pts).astype(np.int32)],1)
                for i in range(len(NAMES)):
                    shapes=[(g,1) for p,g in rows if p["class_id"]==i and g.intersects(window)]
                    pred=rasterize(shapes,out_shape=(640,640),transform=Affine.translation(x,y),
                                   dtype="uint8") if shapes else np.zeros((640,640),np.uint8)
                    counts[i]+=np.array([np.count_nonzero(ref[i]&pred),np.count_nonzero(pred),
                                         np.count_nonzero(ref[i])],np.int64)
            total+=counts
        for cls,(tp,pred,gt) in zip(NAMES,counts):
            results.append(dict(split=name,category=cls,intersection=int(tp),predicted=int(pred),reference=int(gt),
                                pixel_precision=round(float(tp/max(pred,1)),6),
                                pixel_recall=round(float(tp/max(gt,1)),6),
                                pixel_IoU=round(float(tp/max(gt+pred-tp,1)),6)))
    return results


def path_for(g):
    out=[]
    for poly in getattr(g,"geoms",[g]):
        for ring in [poly.exterior,*poly.interiors]:
            out.append("M"+" ".join(f"{x:.1f},{y:.1f}" for x,y in ring.coords)+"Z")
    return "".join(out)


def viewer(src,rows,out):
    scale=2800/max(src.width,src.height)
    w,h=round(src.width*scale),round(src.height*scale)
    rgb=src.read([1,2,3],out_shape=(3,h,w),resampling=Resampling.bilinear)
    rgb[:,src.dataset_mask(out_shape=(h,w))==0]=np.array([[22],[36],[44]])
    Image.fromarray(np.moveaxis(rgb,0,-1)).save(out/"base.jpg",quality=94)
    info=[dict(id=p["object_id"],c=p["class_id"],s=p["confidence"],b=[p[k] for k in ("x_min","y_min","x_max","y_max")],
               lat=p["latitude"],lon=p["longitude"],tile=p["tile_name"],d=path_for(geom)) for p,geom in rows]
    metadata=out/"metadata.json"
    minimum=json.loads(metadata.read_text(encoding="utf8")).get("confidence_threshold",.25) if metadata.exists() else .25
    data=dict(w=src.width,h=src.height,names=VI,colors=COLORS,items=info,min_conf=minimum)
    template=Path(__file__).with_name("viewer.html").read_text(encoding="utf8")
    (out/"kiem_tra.html").write_text(template.replace("__PAYLOAD__",json.dumps(data,ensure_ascii=False).replace("<",r"\u003c")),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--previous",type=Path)
    parser.add_argument("--previous-tag",default="V2")
    parser.add_argument("--tag",default="V3")
    args=parser.parse_args()
    table=[]
    with rasterio.open(ROOT.parent/"outputs/orthomosaic_cog.tif") as src:
        for tag,folder in [(args.previous_tag,args.previous),(args.tag,args.folder)]:
            if not folder:
                continue
            rows=repixel(src,folder)
            for item in evaluate_map(rows):
                table.append(dict(model=tag,**item))
                if item["split"]=="combined18":
                    print(tag,item)
            if folder==args.folder:
                viewer(src,rows,folder)
    with (args.folder/"pixel_metrics.csv").open("w",encoding="utf-8-sig",newline="") as fp:
        writer=csv.DictWriter(fp,fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
