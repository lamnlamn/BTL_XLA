"""Fine-tune with validation checkpoint selection that balances the three requested classes."""
import argparse,csv,json,os,shutil
from datetime import datetime
from pathlib import Path
os.environ.setdefault("YOLO_OFFLINE","true")
from ultralytics import YOLO
from ultralytics.utils.torch_utils import strip_optimizer
from datasets import ROOT,NAMES,build
from train import evaluate

TARGETS=("building","road","grass")
def focus_metrics(metrics):
    values={}
    for j,c in enumerate(metrics.box.ap_class_index):
        row=list(map(float,metrics.class_result(j)))
        values[NAMES[int(c)]]={"box_AP50":row[2],"mask_AP50":row[6]}
    target=[values.get(n,{}).get(k,0) for n in TARGETS for k in ("box_AP50","mask_AP50")]
    score=min(target)+.15*sum(target)/len(target)+.1*(metrics.box.map50+metrics.seg.map50)
    return values,float(score)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--epochs",type=int,default=35)
    p.add_argument("--imgsz",type=int,default=512)
    p.add_argument("--freeze",type=int,default=10)
    p.add_argument("--lr",type=float,default=.00045)
    p.add_argument("--init",type=Path,default=ROOT/"weights/best.pt")
    p.add_argument("--repeat-source",action="append",default=[])
    p.add_argument("--mosaic",type=float,default=.1)
    a=p.parse_args()
    data=build()
    from sampling import sampled_data
    data=sampled_data(data,a.repeat_source)
    model=YOLO(str(a.init.resolve(strict=True)))
    if model.task!="segment" or model.names!=dict(enumerate(NAMES)):raise ValueError("Wrong model")
    best=[-1.0]
    def checkpoint(t):
        if t.epoch>=t.epochs:return
        import torch
        if torch.load(t.last,map_location="cpu",weights_only=False).get("epoch")!=t.epoch:return
        values,score=focus_metrics(t.validator.metrics)
        row={"epoch":t.epoch+1,"focus_score":score,**{f"{n}_{k}":v for n,rec in values.items() for k,v in rec.items()}}
        target=Path(t.save_dir)/"focus_metrics.csv"
        exists=target.exists()
        with target.open("a",newline="") as fp:
            w=csv.DictWriter(fp,fieldnames=row)
            if not exists:w.writeheader()
            w.writerow(row)
        if score>best[0]:
            best[0]=score
            shutil.copyfile(t.last,Path(t.save_dir)/"weights/best_focus.pt")
            (Path(t.save_dir)/"focus_selection.json").write_text(json.dumps(row,indent=2),encoding="utf8")
        print("FOCUS",json.dumps(row),flush=True)
    model.add_callback("on_fit_epoch_end",checkpoint)
    name="v5_"+data.parent.name+"_"+datetime.now().strftime("%Y%m%d_%H%M%S")
    model.train(data=str(data),device="cpu",epochs=a.epochs,patience=18,batch=4,imgsz=a.imgsz,workers=0,
                freeze=a.freeze,seed=42,optimizer="AdamW",lr0=a.lr,cos_lr=True,
                warmup_epochs=1,warmup_bias_lr=a.lr,degrees=25,translate=.06,scale=.35,
                flipud=.5,fliplr=.5,mosaic=a.mosaic,close_mosaic=min(8,a.epochs//3),hsv_s=.3,hsv_v=.25,mask_ratio=2,
                amp=False,plots=True,project=str(ROOT/"runs/segment"),name=name,verbose=False)
    folder=Path(model.trainer.save_dir)
    custom=folder/"weights/best_focus.pt"
    strip_optimizer(custom)
    for label,file in [("standard","best.pt"),("focus","best_focus.pt")]:
        evaluate(YOLO(str(folder/"weights"/file)),data,"val",folder/("validation_"+label),a.imgsz,"cpu")
    (ROOT/"reports/improvement_v5/latest_run.json").write_text(json.dumps(dict(run=str(folder),data=str(data),imgsz=a.imgsz,
        frozen_layers=a.freeze,recipe=dict(lr=a.lr,warmup_bias_lr=a.lr,targets=TARGETS,repetitions=a.repeat_source,mosaic=a.mosaic)),indent=2),encoding="utf8")
    print(folder,flush=True)
if __name__=="__main__":
    main()
