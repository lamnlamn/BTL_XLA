"""Run small regression checks without training or changing the project datasets."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import yaml
from PIL import Image
from shapely.geometry import box
from datasets import NAMES, build, parse_label
from add_data import import_data
from export_tif import consolidate, starts


class PipelineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root/"dataset"
        self.src = self.base/"sources/first"
        self.src.mkdir(parents=True)
        (self.src/"data.yaml").write_text(yaml.safe_dump({"names":NAMES}))
        for s,color in [("train","red"),("val","blue")]:
            (self.src/"images"/s).mkdir(parents=True)
            (self.src/"labels"/s).mkdir(parents=True)
            Image.new("RGB",(32,32),color).save(self.src/f"images/{s}/{s}.png")
            (self.src/f"labels/{s}/{s}.txt").write_text(
                "".join(f"{c} 0 0 0.5 0 0.{c+1} 1\n" for c in range(5)))

    def test_import_and_snapshot(self):
        before = build(self.base)
        self.assertEqual(before,build(self.base))
        f = self.root/"new"
        (f/"train/images").mkdir(parents=True)
        (f/"train/labels").mkdir()
        (f/"data.yaml").write_text(yaml.safe_dump({"names":NAMES[::-1]}))
        Image.new("RGB",(32,32),"green").save(f/"train/images/a.png")
        (f/"train/labels/a.txt").write_text("0 0 0 1 0 1 1")
        after = import_data(f,"more",base=self.base)
        self.assertNotEqual(before,after)
        self.assertEqual(after,build(self.base))
        self.assertTrue((after.parent/"labels/train/more__a.txt").read_text().startswith("4 "))
        self.assertFalse((before.parent/"labels/train/more__a.txt").exists())
        with self.assertRaises(ValueError):
            import_data(f,"dup",base=self.base)
        self.assertFalse((self.base/"sources/dup").exists())
        with self.assertRaises(FileExistsError):
            import_data(f,"more",base=self.base)

    def test_cvat(self):
        path=self.root/"cvat.zip"
        Image.new("RGB",(32,32),"yellow").save(self.root/"x.png")
        with ZipFile(path,"w") as z:
            z.writestr("annotations.xml",'<annotations><image name="x.png" width="32" height="32">'
                       '<polygon label="tree" points="1,1;16,1;16,30"/></image></annotations>')
        out=import_data(path,"cvat",self.root,split="test",base=self.base)
        self.assertTrue((out.parent/"labels/test/cvat__x.txt").read_text().startswith("2 "))

    def test_invalid(self):
        f=self.root/"wrong.txt"
        for coords in ("0 .2 .2 .1 .1","0 0 0 1 1 1 0 0 1","0 0 0 2 0 1 1","6 0 0 1 0 1 1"):
            f.write_text(coords)
            with self.assertRaises(ValueError):
                parse_label(f,range(5))
        (self.src/"labels/val/val.txt").unlink()
        with self.assertRaises(ValueError):
            build(self.base)

    def test_geometry(self):
        for dim in (50,640,641,5598,7239):
            covered = {p for x in starts(dim,640) for p in range(x,min(dim,x+640))}
            self.assertEqual(covered,set(range(dim)))
        first=dict(cls=0,geom=box(0,0,100,100),cut=False,score=.8,tile="a")
        second=dict(first,geom=box(5,5,90,90),cut=True,score=.9,tile="b")
        self.assertEqual(consolidate([first,second]),[first])
        road=consolidate([dict(first,cls=3),dict(second,cls=3,geom=box(80,0,120,100))])
        self.assertEqual(len(road),1)
        self.assertEqual(road[0]["geom"].area,12000)

    def test_semantic_hole_preservation(self):
        import numpy as np
        import cv2
        from prepare_focus_v5 import convert
        mask=np.full((160,160),9,np.uint8)
        mask[40:120,50:110]=2
        text=convert(mask)
        file=self.root/"holes.txt"
        file.write_text(text)
        parse_label(file,range(5))
        predicted=np.zeros_like(mask)
        for line in text.splitlines():
            cls,*coords=line.split()
            if cls!="4":continue
            xy=np.rint(np.array(coords,float).reshape(-1,2)*160).astype(np.int32)
            cv2.fillPoly(predicted,[xy],1)
        self.assertEqual(int(predicted[70,80]),0)
        truth=mask==9
        iou=np.count_nonzero(predicted&truth)/np.count_nonzero((predicted>0)|truth)
        self.assertGreater(iou,.98)

    def test_segmentation_envelope(self):
        import torch
        from envelope_validator import envelope_boxes
        masks=torch.zeros((2,20,30),dtype=torch.bool)
        masks[0,3:10,5:13]=True
        boxes=envelope_boxes(masks,(80,120))
        self.assertTrue(torch.equal(boxes[0],torch.tensor([20.,12.,52.,40.])))
        self.assertTrue(torch.equal(boxes[1],torch.zeros(4)))

    def test_sampling_keeps_sources_and_validation(self):
        import json
        from sampling import sampled_data
        self.src.rename(self.src.with_name("first_batch"))
        data=build(self.base)
        sampled=sampled_data(data,["first_batch=3"])
        draws=(sampled.parent/"train.txt").read_text().splitlines()
        self.assertEqual(len(draws),3)
        for path in draws:
            self.assertTrue((sampled.parent/path).is_file())
        config=yaml.safe_load(sampled.read_text())
        self.assertEqual((sampled.parent/config["val"]).resolve(),(data.parent/"images/val").resolve())
        self.assertEqual(json.loads((sampled.parent/"sampling.json").read_text())["base_version"],data.parent.name)


if __name__ == "__main__":
    unittest.main()
