"""Run a trained five-class checkpoint on a GeoTIFF. Pixel boxes are on the original full raster."""
import argparse
import csv
import json
import hashlib
import os
from collections import Counter
from datetime import datetime
from pathlib import Path

os.environ.setdefault("YOLO_OFFLINE","true")
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.windows import Window
from rasterio.enums import Resampling
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.affinity import translate, affine_transform
from ultralytics import YOLO
from datasets import ROOT, NAMES, build
from train import evaluate

COLORS = ["#fb7185", "#0284ff", "#16a34a", "#f59e0b", "#bef264"]


def starts(dim, side):
    end = max(0,dim-side)
    return sorted(set(range(0,end, max(1,int(side*0.75)))) | {end})


def parts(geometry):
    if geometry.is_empty:
        return
    if isinstance(geometry, Polygon):
        yield geometry
    elif hasattr(geometry,"geoms"):
        for g in geometry.geoms:
            yield from parts(g)


def scan(model, src, side, conf, device, imgsz=512, regions=None):
    candidates = []
    for y in starts(src.height,side):
        for x in starts(src.width,side):
            width, height = min(side,src.width-x), min(side,src.height-y)
            if regions is not None and not any(box(x,y,x+width,y+height).intersects(region) for region in regions):
                continue
            win = Window(x,y,width,height)
            valid = src.dataset_mask(window=win)>0
            if not valid.any():
                continue
            rgb = np.moveaxis(src.read((1,2,3),window=win),0,-1)
            rgb[~valid] = 255
            result, = model.predict(np.ascontiguousarray(rgb[:,:,::-1]),imgsz=imgsz,
                                    retina_masks=True,conf=conf,device=device,
                                    verbose=False,save=False)
            if result.masks is None:
                continue
            for mask, det in zip(result.masks.data.cpu().numpy(), result.boxes, strict=True):
                valid_mask = (mask>0.5) & valid
                if not valid_mask.any():
                    continue
                # Pixel-edge coordinates, retaining holes and disconnected pieces.
                polygons = []
                for geom, _ in shapes(valid_mask.astype("uint8"),mask=valid_mask):
                    polygons.extend(parts(make_valid(shape(geom))))
                if not polygons:
                    continue
                local = unary_union(polygons).simplify(1.0,preserve_topology=True)
                l,t,r,b = local.bounds
                cut = ((l<=1 and x>0) or (t<=1 and y>0) or
                       (r>=width-1 and x+width<src.width) or (b>=height-1 and y+height<src.height))
                candidates.append(dict(cls=int(det.cls.item()),score=float(det.conf.item()),
                                       geom=translate(local,xoff=x,yoff=y),cut=bool(cut),tile=f"x{x}_y{y}"))
    return candidates


def consolidate(candidates, min_area=64):
    # Keep complete views of discrete objects. A confidence-ordered suppression cannot
    # resolve two disjoint halves or conflicting class predictions.
    output = []
    for cls in range(len(NAMES)):
        group = []
        for item in candidates:
            if item["cls"] != cls:
                continue
            remaining = [g for g in parts(item["geom"]) if g.area >= min_area]
            if remaining:
                group.append(dict(item,geom=unary_union(remaining)))
        if not group:
            continue
        if cls in (3,4):
            # Merge connected surface fragments per class; score is max contributing confidence.
            for poly in parts(unary_union([d["geom"] for d in group])):
                hits = [d for d in group if poly.intersection(d["geom"]).area>0]
                best = max(hits,key=lambda d:d["score"])
                output.append(dict(best,geom=poly, primary=best["tile"],tile="|".join(sorted({d["tile"] for d in hits}))))
            continue
        keep = []
        for item in sorted(group,key=lambda d:(d["cut"], -d["score"])):
            g = item["geom"]
            for prev in keep:
                h = prev["geom"]
                if not g.intersects(h):
                    continue
                a = g.intersection(h).area
                if a/(g.area+h.area-a) >= 0.45 or a/min(g.area,h.area)>=0.70:
                    break
            else:
                keep.append(item)
        output.extend(keep)
    return output


def write_outputs(src, rows, output):
    t = src.transform
    to_lonlat = Transformer.from_crs(src.crs,4326,always_xy=True).transform
    features,boxes = [],[]
    scale = min(1.0,1600/max(src.height,src.width))
    w,h = round(src.width*scale), round(src.height*scale)
    rgb = src.read((1,2,3),out_shape=(3,h,w),resampling=Resampling.bilinear)
    preview = Image.fromarray(np.moveaxis(rgb,0,-1))
    boxes_preview=preview.copy()
    draw_boxes=ImageDraw.Draw(boxes_preview,"RGBA")
    draw = ImageDraw.Draw(preview,"RGBA")
    fields = ["object_id","class_id","class_name","confidence","x_min","y_min","x_max","y_max",
              "longitude","latitude","tiles","source","tile_name","x_offset","y_offset"]
    with (output/"detections.csv").open("w",newline="",encoding="utf-8-sig") as fp:
        writer = csv.DictWriter(fp,fieldnames=fields)
        writer.writeheader()
        for number,det in enumerate(rows,1):
            g = det["geom"]
            world = affine_transform(g,[t.a,t.b,t.d,t.e,t.c,t.f])
            gps = transform(world,to_lonlat,interleaved=False)
            if not gps.is_valid:
                gps = make_valid(gps)
            rings = [orient(p,sign=1.0) for p in parts(gps)]
            geometry = rings[0] if len(rings)==1 else MultiPolygon(rings)
            point = geometry.representative_point()
            tile=det.get("primary",det["tile"])
            x,y=tile.split("_")
            row = dict(zip(fields,[number,det["cls"],NAMES[det["cls"]],round(det["score"],6),
                                  *g.bounds,point.x,point.y,det["tile"],Path(src.name).name,tile,int(x[1:]),int(y[1:])],strict=True))
            writer.writerow(row)
            features.append(dict(type="Feature",properties=row,geometry=mapping(geometry)))
            world_box=affine_transform(box(*g.bounds),[t.a,t.b,t.d,t.e,t.c,t.f])
            gps_box=orient(transform(world_box,to_lonlat,interleaved=False),sign=1.0)
            boxes.append(dict(type="Feature",properties=row,geometry=mapping(gps_box)))
            left,top,right,bottom=g.bounds
            draw_boxes.rectangle([left*w/src.width,top*h/src.height,right*w/src.width,bottom*h/src.height],
                                 outline=COLORS[det["cls"]],width=2)
            for part in parts(g):
                points = [(x*w/src.width,y*h/src.height) for x,y in part.exterior.coords]
                draw.line(points,fill=COLORS[det["cls"]],width=3)
    preview.save(output/"preview.jpg",quality=93)
    boxes_preview.save(output/"boxes.jpg",quality=93)
    (output/"boxes.geojson").write_text(json.dumps(dict(type="FeatureCollection",features=boxes),
                                                       allow_nan=False),encoding="utf8")
    (output/"detections.geojson").write_text(json.dumps(dict(type="FeatureCollection",features=features),
                                                        allow_nan=False),encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--source",type=Path,default=ROOT.parent/"outputs/orthomosaic_cog.tif")
    parser.add_argument("--conf",type=float,help="Override per-class operating thresholds with one common value")
    parser.add_argument("--thresholds",type=Path,help="Validation-calibrated JSON, otherwise read checkpoint metadata")
    parser.add_argument("--side",type=int,default=640)
    parser.add_argument("--imgsz",type=int,help="Network size, defaults to the selected checkpoint metadata or 512")
    parser.add_argument("--min-area",type=float,default=64,help="Smallest retained polygon fragment in original square pixels")
    parser.add_argument("--review-roads",action="store_true",help="Extra low-score road proposals for visual review only")
    parser.add_argument("--device",default="cpu")
    parser.add_argument("--test",action="store_true",help="Evaluate current labeled test split before inference")
    parser.add_argument("--viewer",action="store_true",help="Also generate an offline HTML inspector")
    args = parser.parse_args()
    threshold_file=args.thresholds or args.weights.with_suffix(".json")
    if args.thresholds and not args.thresholds.is_file():parser.error("Threshold JSON does not exist")
    threshold_data=json.loads(threshold_file.read_text(encoding="utf8")) if threshold_file.exists() else {}
    if args.conf is None and threshold_data.get("weights_sha256") and threshold_data["weights_sha256"]!=hashlib.sha256(args.weights.read_bytes()).hexdigest():
        parser.error("Threshold metadata belongs to another checkpoint. Select its matching JSON or override --conf.")
    class_thresholds=threshold_data.get("class_thresholds",dict.fromkeys(NAMES,.25)) if args.conf is None else dict.fromkeys(NAMES,args.conf)
    if set(class_thresholds)!=set(NAMES) or not all(0<float(v)<1 for v in class_thresholds.values()):
        parser.error("Need confidence thresholds for all five classes, each between 0 and 1")
    class_thresholds={k:float(v) for k,v in class_thresholds.items()}
    args.conf=min(class_thresholds.values())
    if args.imgsz is None:
        selection=args.weights.with_suffix(".json")
        args.imgsz=int(json.loads(selection.read_text(encoding="utf8")).get("imgsz",512)) if selection.exists() else 512
    if args.imgsz<256 or args.imgsz%32:
        parser.error("imgsz must be a multiple of 32, at least 256")
    if args.side<64 or not 0 < args.conf < 1 or args.min_area < 0:
        parser.error("Need side >= 64, min-area >= 0 and 0 < conf < 1")
    model = YOLO(str(args.weights.resolve(strict=True)))
    if model.task!="segment" or model.names!=dict(enumerate(NAMES)):
        parser.error("Need a project segmentation checkpoint")
    out = ROOT/"outputs/segment"/(args.source.stem+"_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir(parents=True,exist_ok=False)
    print(out,flush=True)
    if args.test:
        data = build()
        if not (data.parent/"images/test").is_dir():
            parser.error("Test images and labels missing")
        evaluate(model,data,"test",out,args.imgsz,args.device)
    with rasterio.open(args.source) as src:
        if not src.crs or src.count<3 or set(src.dtypes[:3])!={"uint8"}:
            raise ValueError("Expected a georeferenced uint8 RGB(A) TIFF")
        threshold = min(args.conf,0.05) if args.review_roads else args.conf
        candidates = scan(model,src,args.side,threshold,args.device,args.imgsz)
        raw = [d for d in candidates if d["score"]>=class_thresholds[NAMES[d["cls"]]]]
        objects = consolidate(raw,args.min_area)
        write_outputs(src, objects, out)
        review = []
        if args.review_roads:
            folder = out/"review_only_road"
            folder.mkdir()
            review = consolidate([d for d in candidates if d["cls"]==3 and d["score"]<class_thresholds["road"]],args.min_area)
            write_outputs(src,review,folder)
        meta = dict(weights=str(args.weights.resolve()),source=str(args.source.resolve()),
                    weights_sha256=hashlib.sha256(args.weights.read_bytes()).hexdigest(),
                    source_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
                    width=src.width,height=src.height,transform=list(src.transform)[:6],imgsz=args.imgsz,
                    primary_tile="highest confidence contributing tile, offsets already applied in CSV",
                    box_geometry="axis-aligned pixel envelope of the final mask transformed at all four corners",
                    source_crs=str(src.crs),output_crs="WGS84 longitude, latitude",
                    bbox="pixel edges on full image, origin top left", point="interior point",
                    tile_side=args.side, confidence_threshold=args.conf, raw=len(raw),
                    class_confidence_thresholds=class_thresholds,
                    min_fragment_pixels=args.min_area, review_only_roads=len(review),
                    review_min_conf=threshold if args.review_roads else None,
                    objects=len(objects), counts=dict(Counter(NAMES[d["cls"]] for d in objects)),
                    colors=dict(zip(NAMES,COLORS)), surfaces="union per class, max contributing score",
                    test_data=str(data) if args.test else None)
        (out/"metadata.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding="utf8")
        if args.viewer:
            from inspect_map import viewer
            features=json.loads((out/"detections.geojson").read_text(encoding="utf8"))["features"]
            viewer(src,[(f["properties"],item["geom"]) for f,item in zip(features,objects,strict=True)],out)
        print(meta,flush=True)


if __name__=="__main__":
    main()
