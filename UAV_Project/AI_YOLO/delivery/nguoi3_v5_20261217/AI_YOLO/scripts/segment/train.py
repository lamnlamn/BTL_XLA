"""Create a dataset version, fine-tune YOLO26n-seg and evaluate the best weights."""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path

os.environ.setdefault("YOLO_OFFLINE", "true")
from ultralytics import YOLO
from datasets import ROOT, NAMES, build


def evaluate(model, data, split, folder, imgsz, device, validator=None):
    folder=Path(folder).resolve()
    overrides={"validator":validator} if validator is not None else {}
    metrics = model.val(data=str(data), split=split, imgsz=imgsz, batch=4, device=device,
                        workers=0, plots=True, project=str(folder), name=split+"_best",
                        exist_ok=False, verbose=False,**overrides)
    result = {"split":split, "metrics":{k:float(v) for k,v in metrics.results_dict.items()},
              "classes":{}}
    for i,c in enumerate(metrics.box.ap_class_index):
        vals = metrics.class_result(i)
        result["classes"][NAMES[int(c)]] = dict(zip(
            ("box_P","box_R","box_AP50","box_AP50_95","mask_P","mask_R","mask_AP50","mask_AP50_95"),
            map(float, vals), strict=True))
    target = Path(metrics.save_dir)/"metrics.json"
    target.write_text(json.dumps(result,indent=2),encoding="utf8")
    print(target,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs",type=int,default=50)
    parser.add_argument("--batch",type=int,default=4)
    parser.add_argument("--freeze",type=int,default=0,help="Freeze the first N layers")
    parser.add_argument("--lr",type=float,default=0.001)
    parser.add_argument("--imgsz",type=int,default=512)
    parser.add_argument("--device",default="cpu")
    parser.add_argument("--repeat-source",action="append",default=[],metavar="NAME=COUNT",help="Oversample a training source. Validation and test stay unchanged.")
    parser.add_argument("--init",type=Path,help="Earlier five-class segment best.pt; starts a NEW run")
    parser.add_argument("--resume",type=Path,help="Resume an interrupted run from its last.pt")
    parser.add_argument("--check",action="store_true",help="Build and verify dataset only")
    parser.add_argument("--test",action="store_true",help="Also evaluate on a labeled test split")
    args = parser.parse_args()
    data = build()
    base_data = data
    if args.check:
        return
    if args.repeat_source:
        from sampling import sampled_data
        try:
            data=sampled_data(base_data,args.repeat_source)
        except ValueError as exc:
            parser.error(str(exc))
    if args.resume:
        if args.init:
            parser.error("Choose --resume or --init")
        import torch
        checkpoint=args.resume.resolve(strict=True)
        state=torch.load(checkpoint,map_location="cpu",weights_only=False)
        resumed_data=Path(state["train_args"]["data"]).resolve()
        sampling_file=resumed_data.parent/"sampling.json"
        same_base=sampling_file.exists() and json.loads(sampling_file.read_text())["base_version"]==base_data.parent.name
        if resumed_data!=data.resolve() and not same_base:
            parser.error("Resume requires the same immutable dataset snapshot")
        data=resumed_data
        if state.get("epoch",-1)<0 or state.get("optimizer") is None:
            parser.error("Use an unfinished last.pt with optimizer state")
        model=YOLO(str(checkpoint))
        model.train(resume=True,device=args.device)
        folder=Path(model.trainer.save_dir)
        evaluate(YOLO(str(folder/"weights/best.pt")),data,"val",folder,args.imgsz,args.device)
        return
    if args.test and not (base_data.parent/"images/test").exists():
        parser.error("No labeled test split")
    weights = (args.init or ROOT/"weights/yolo26n-seg.pt").resolve(strict=True)
    model = YOLO(str(weights))
    if model.task != "segment" or (args.init and model.names != dict(enumerate(NAMES))):
        parser.error("Select a compatible instance segmentation checkpoint with the five project classes")
    run = "uav_" + data.parent.name + "_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    model.train(data=str(data), device=args.device, epochs=args.epochs, patience=18,
                batch=args.batch, imgsz=args.imgsz, workers=0, seed=42, optimizer="AdamW",
                lr0=args.lr, freeze=args.freeze, warmup_epochs=1, warmup_bias_lr=args.lr, degrees=30, translate=0.08, scale=0.3,
                flipud=0.5, fliplr=0.5, mosaic=0.35, close_mosaic=min(8,args.epochs//4),
                hsv_s=0.45, hsv_v=0.3, mask_ratio=2, amp=False, plots=True,
                project=str(ROOT/"runs/segment"), name=run, exist_ok=False, verbose=False)
    folder = Path(model.trainer.save_dir)
    best = folder/"weights/best.pt"
    print("Best checkpoint:",best,flush=True)
    for split in (["val","test"] if args.test else ["val"]):
        evaluate(YOLO(str(best)),data,split,folder,args.imgsz,args.device)


if __name__ == "__main__":
    main()
