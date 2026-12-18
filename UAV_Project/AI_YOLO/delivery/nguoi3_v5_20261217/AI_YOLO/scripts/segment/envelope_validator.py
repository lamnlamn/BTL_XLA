"""Score segmentation-derived boxes, matching the geometry used by the CSV exporter."""
import torch
from ultralytics.models.yolo.segment.val import SegmentationValidator
def envelope_boxes(masks,network_hw):
    masks=masks.bool()
    n,h,w=masks.shape
    if n==0:return torch.empty((0,4),device=masks.device,dtype=torch.float32)
    x=torch.arange(w,device=masks.device)[None]
    y=torch.arange(h,device=masks.device)[None]
    mx=masks.any(1);my=masks.any(2)
    left=torch.where(mx,x,w).amin(1)
    right=torch.where(mx,x+1,0).amax(1)
    top=torch.where(my,y,h).amin(1)
    bottom=torch.where(my,y+1,0).amax(1)
    boxes=torch.stack([left,top,right,bottom],1).float()
    boxes[~masks.flatten(1).any(1)]=0
    nh,nw=network_hw
    return boxes*torch.tensor([nw/w,nh/h,nw/w,nh/h],device=masks.device)
class EnvelopeValidator(SegmentationValidator):
    def postprocess(self,preds):
        proto=preds[0][1] if isinstance(preds[0],tuple) else preds[1]
        hw=[4*x for x in proto.shape[2:]]
        out=super().postprocess(preds)
        for prediction in out:
            prediction["bboxes"]=envelope_boxes(prediction["masks"],hw).to(prediction["bboxes"].dtype)
        return out
