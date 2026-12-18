"""Check source CRS against camera GPS and validate pixel, bbox and mask handoff."""
import argparse
import csv
import json
import math
import hashlib
from pathlib import Path
from collections import Counter
import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from shapely import transform
from shapely.affinity import affine_transform
from shapely.geometry import shape, box, Point
from datasets import ROOT, NAMES

PROJECT=ROOT.parent


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def degrees(values):
    return sum(float(n)/60**i for i,n in enumerate(values))


def source_checks(path=None):
    default=PROJECT/"outputs/orthomosaic_cog.tif"
    path=Path(path or default)
    raw_match=None
    with rasterio.open(path) as src:
        if not src.crs:
            raise ValueError("Missing CRS")
        if path.resolve()==default.resolve() and path.with_name("orthomosaic_raw.tif").exists():
            with rasterio.open(path.with_name("orthomosaic_raw.tif")) as raw:
                raw_match=src.crs==raw.crs and src.shape==raw.shape and src.transform.almost_equals(raw.transform)
                if not raw_match:
                    raise ValueError("COG and original have different georeferencing")
        gps=Transformer.from_crs(4326,src.crs,always_xy=True)
        wgs=Transformer.from_crs(src.crs,4326,always_xy=True)
        points=[]
        files=[f for f in (PROJECT/"raw_images").rglob("*") if f.suffix.lower() in [".jpg",".jpeg",".tif",".tiff"]] if path.resolve()==default.resolve() else []
        valid=src.dataset_mask()
        for f in files:
            with Image.open(f) as im:
                info=im.getexif().get_ifd(34853)
                if not info or not all(k in info for k in range(1,5)):
                    continue
                x=degrees(info[4])*(-1 if info[3]=="W" else 1)
                y=degrees(info[2])*(-1 if info[1]=="S" else 1)
                px,py=~src.transform*gps.transform(x,y)
                inside=0<=px<src.width and 0<=py<src.height
                points.append((x,y,inside,inside and bool(valid[int(py),int(px)])))
        result=dict(file=path.name,sha256=sha(path),width=src.width,height=src.height,
                    source_crs=str(src.crs),transform=list(src.transform)[:6],
                    bbox_wgs84=wgs.transform_bounds(*src.bounds),raw_cog_match=raw_match,
                    photos=len(files),gps=len(points),camera_in_bounds=sum(p[2] for p in points),
                    camera_over_valid_pixels=sum(p[3] for p in points),
                    camera_median_lonlat=np.median([p[:2] for p in points],axis=0).tolist() if points else None,
                    note="Camera locations test area consistency only. No independent surveyed control points.")
        return result


def validate(folder,path):
    meta=json.loads((folder/"metadata.json").read_text(encoding="utf8"))
    with (folder/"detections.csv").open(encoding="utf-8-sig",newline="") as fp:
        rows=list(csv.DictReader(fp))
    if len(rows)!=meta["objects"] or Counter(r["class_name"] for r in rows)!=meta["counts"]:
        raise ValueError("Object counts mismatch")
    maximum=0.0
    with rasterio.open(path) as src:
        assert (src.width,src.height)==(meta["width"],meta["height"]) and str(src.crs)==meta["source_crs"]
        assert np.allclose(list(src.transform)[:6],meta["transform"],rtol=0,atol=1e-10)
        if "source_sha256" in meta:
            assert sha(path)==meta["source_sha256"]
        inv=~src.transform
        gps=Transformer.from_crs(4326,src.crs,always_xy=True).transform
        for name in ["detections.geojson","boxes.geojson"]:
            data=json.loads((folder/name).read_text(encoding="utf8"))
            assert data["type"]=="FeatureCollection"
            for n,(row,feature) in enumerate(zip(rows,data["features"],strict=True),1):
                p=feature["properties"]
                assert {k:str(v) for k,v in p.items()}==row and p["object_id"]==n
                assert p["class_name"]==NAMES[p["class_id"]] and meta["confidence_threshold"]-1e-6<=p["confidence"]<=1
                assert p["confidence"]>=meta.get("class_confidence_thresholds",{}).get(p["class_name"],meta["confidence_threshold"])-1e-6
                assert p["tile_name"] in p["tiles"].split("|")
                assert p["tile_name"]==f'x{p["x_offset"]}_y{p["y_offset"]}'
                geom=shape(feature["geometry"])
                assert geom.geom_type in ("Polygon","MultiPolygon") and not geom.is_empty and geom.is_valid
                assert geom.covers(Point(p["longitude"],p["latitude"]))
                px=affine_transform(transform(geom,gps,interleaved=False),[inv.a,inv.b,inv.d,inv.e,inv.c,inv.f])
                bounds=[p[c] for c in ("x_min","y_min","x_max","y_max")]
                assert 0<=bounds[0]<bounds[2]<=src.width and 0<=bounds[1]<bounds[3]<=src.height
                assert box(*bounds).intersects(box(p["x_offset"],p["y_offset"],p["x_offset"]+meta["tile_side"],p["y_offset"]+meta["tile_side"]))
                diff=max(abs(u-v) for u,v in zip(bounds,px.bounds))
                if diff>1e-4:
                    raise ValueError(f"{name} #{n} {diff}")
                maximum=max(maximum,diff)
    report=dict(objects=len(rows),valid_geojson_features=2*len(rows),counts=meta["counts"],
                max_roundtrip_error_pixels=maximum,source=source_checks(path))
    (folder/"checks.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path)
    parser.add_argument("--source",type=Path,default=PROJECT/"outputs/orthomosaic_cog.tif")
    args=parser.parse_args()
    if args.folder:
        print(validate(args.folder,args.source))
    else:
        result=source_checks()
        print(result)
        (ROOT/"reports/crs_check.json").write_text(json.dumps(result,indent=2),encoding="utf8")
