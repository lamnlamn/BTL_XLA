"""Build validation candidates by averaging compatible EMA checkpoint weights."""
import argparse,copy,json
from pathlib import Path
import torch
from datasets import NAMES
def average(early,later,run):
    one=torch.load(early,map_location="cpu",weights_only=False)
    two=torch.load(later,map_location="cpu",weights_only=False)
    a=one["ema"] if one.get("ema") is not None else one["model"]
    b=two["ema"] if two.get("ema") is not None else two["model"]
    if a.names!=b.names or a.names!=dict(enumerate(NAMES)):raise ValueError("Different classes")
    left=a.float().state_dict();right=b.float().state_dict()
    if set(left)!=set(right) or any(left[k].shape!=right[k].shape for k in left):raise ValueError("Different architectures")
    output=[]
    for alpha in (.25,.5,.75):
        model=copy.deepcopy(b).float()
        state={k:(alpha*left[k]+(1-alpha)*right[k] if left[k].is_floating_point() else right[k]) for k in left}
        model.load_state_dict(state,strict=True)
        model.eval()
        item=dict(two)
        item.update(model=model.half(),ema=None,optimizer=None,epoch=-1,updates=None,
                    train_metrics=None)
        filename=run/"weights"/f"average_{int(alpha*100):02d}.pt"
        torch.save(item,filename)
        output.append(dict(path=str(filename.resolve()),early_weight=alpha,later_weight=1-alpha,
                           early=str(early.resolve()),later=str(later.resolve())))
    (run/"averaging.json").write_text(json.dumps(output,indent=2),encoding="utf8")
    return output
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--early",type=Path,required=True);p.add_argument("--later",type=Path,required=True);p.add_argument("--run",type=Path,required=True)
    args=p.parse_args();print(average(args.early,args.later,args.run))
