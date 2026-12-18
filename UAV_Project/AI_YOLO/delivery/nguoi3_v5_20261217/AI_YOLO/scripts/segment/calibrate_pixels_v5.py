"""Choose deployment thresholds by pixel IoU using labeled validation images only."""
import csv,json
from pathlib import Path
import cv2,numpy as np
import rasterio
from rasterio.features import rasterize
from affine import Affine
from shapely.geometry import box
from PIL import Image
from ultralytics import YOLO
from datasets import ROOT,NAMES

def calibrate(selected):
    folder=ROOT/"dataset/segment/versions"/selected["dataset"]
    rows=[r for r in csv.DictReader((folder/"manifest.csv").open(encoding="utf-8-sig")) if r["split"]=="val"]
    thresholds=np.round(np.arange(.05,.851,.025),6)
    counts=np.zeros((5,len(thresholds),3),dtype=np.int64)
    target_counts=np.zeros_like(counts)
    model=YOLO(selected["weights"])
    windows={}
    for row in rows:
        if not row["source"].startswith("tif_"):continue
        records=list(csv.DictReader((ROOT/"dataset/segment/sources"/row["source"]/"windows.csv").open(encoding="utf-8-sig")))
        name=Path(row["original"]).stem
        matches=[r for r in records if name in (r.get("tile"),r.get("name"),f"{r.get('name')}_x{r['x']}_y{r['y']}")]
        if len(matches)!=1:raise ValueError(f"Cannot uniquely locate validation crop {name}")
        window=matches[0]
        windows[row["image"]]=tuple(int(window[k]) for k in ("x","y","width","height"))
    from export_tif import scan
    original=ROOT.parent/"outputs/orthomosaic_cog.tif"
    with rasterio.open(original) as src:
        from rasterio.windows import Window
        for filename,(x,y,w,h) in windows.items():
            raw=np.moveaxis(src.read([1,2,3],window=Window(x,y,w,h)),0,-1)
            with Image.open(folder/"images/val"/filename) as image:
                if not np.array_equal(np.array(image),raw):raise ValueError("Validation window pixels do not match source TIFF")
        regions=[box(x,y,x+w,y+h) for x,y,w,h in windows.values()]
        context=scan(model,src,640,.049,"cpu",selected["imgsz"],regions=regions)
    for row in rows:
        path=folder/"images/val"/row["image"]
        with Image.open(path) as image:w,h=image.size
        truth=np.zeros((5,h,w),np.uint8)
        label=folder/"labels/val"/(path.stem+".txt")
        for line in label.read_text().splitlines():
            c,*xy=line.split()
            points=(np.array(xy,float).reshape(-1,2)*[w,h]).astype(np.int32)
            cv2.fillPoly(truth[int(c)],[points],1)
        scores=np.zeros((5,h,w),np.float32)
        if row["image"] in windows:
            x,y,width,height=windows[row["image"]]
            if (width,height)!=(w,h):raise ValueError("TIF annotation dimensions changed")
            region=box(x,y,x+w,y+h)
            for det in context:
                geometry=det["geom"].intersection(region)
                if geometry.is_empty:continue
                mask=rasterize([(geometry,1)],out_shape=(h,w),transform=Affine.translation(x,y),dtype="uint8")>0
                scores[det["cls"]][mask]=np.maximum(scores[det["cls"]][mask],det["score"])
        else:
            result=model.predict(str(path),imgsz=selected["imgsz"],device="cpu",conf=.049,
                                 retina_masks=True,verbose=False)[0]
            if result.masks is not None:
                for mask,c,confidence in zip(result.masks.data.cpu().numpy(),result.boxes.cls.int().tolist(),result.boxes.conf.tolist(),strict=True):
                    if mask.shape!=(h,w):raise ValueError("Prediction dimensions changed")
                    scores[c][mask>0]=np.maximum(scores[c][mask>0],confidence)
        for c in range(5):
            gt=truth[c]>0
            for j,threshold in enumerate(thresholds):
                pred=scores[c]>=threshold
                contribution=[np.count_nonzero(pred & gt),np.count_nonzero(pred),np.count_nonzero(gt)]
                counts[c,j]+=contribution
                if row["image"] in windows:target_counts[c,j]+=contribution
    curves={};chosen={};points={}
    for c,name in enumerate(NAMES):
        if not np.all(counts[c,:,2]>0):raise ValueError(f"Validation has no ground truth for {name}")
        records=[]
        evaluated=target_counts[c] if name in ("road","grass") else counts[c]
        if not np.all(evaluated[:,2]>0):raise ValueError(f"No positive validation pixels for {name}")
        for threshold,(tp,pred,gt) in zip(thresholds,evaluated,strict=True):
            records.append(dict(confidence=float(threshold),intersection=int(tp),predicted=int(pred),ground_truth=int(gt),
                                pixel_iou=float(tp/max(1,pred+gt-tp)),precision=float(tp/max(1,pred)),recall=float(tp/max(1,gt))))
        best=max(records,key=lambda r:(r["pixel_iou"],r["confidence"]))
        best["validation_scope"]="TIF validation, 4 windows" if name in ("road","grass") else "All 15 validation images"
        chosen[name]=best["confidence"];points[name]=best;curves[name]=records
    return dict(class_thresholds=chosen,validation_operating_points=points,curves=curves,
                validation_images=len(rows),dataset=selected["dataset"],weights_sha256=selected["weights_sha256"],
                context_validation_images=len(windows),
                method="Per-class pixel IoU, confidence grid 0.05 through 0.85 in 0.025 increments. Road/grass use the four TIF validation windows, including negative scrub, to match the target surface definition. Other classes use all 15 validation images. TIF pixels use the same 640px overlapping context windows as deployment. Union of masks per class. No test labels. AP scoring unchanged.")

if __name__=="__main__":
    base=ROOT/"reports/improvement_v5"
    result=calibrate(json.loads((base/"selection.json").read_text()))
    (base/"pixel_calibration_probe.json").write_text(json.dumps(result,indent=2))
    print(result["class_thresholds"])
