"""Stage two manually annotated road windows, without changing training inputs until --activate."""
import argparse,csv,json,shutil
from pathlib import Path
import yaml
from PIL import Image
from datasets import ROOT,SOURCES,NAMES,parse_label,build
WINDOWS=[
 ("road_train","train",1024,6500,640,320,[
 (3,[233,0,350,0,345,154,337,320,216,320,225,143]),
 (4,[0,0,116,0,123,93,119,168,106,222,111,282,100,320,0,320]),
 (4,[374,0,447,0,450,55,463,112,487,160,476,214,480,320,361,320,366,145]),
 (2,[453,0,640,0,640,320,481,320,478,240,495,204,486,150,460,109])]),
 ("road_val","val",1150,1150,500,144,[
 (3,[321,0,443,0,441,70,440,144,315,144,319,69]),
 (4,[0,0,166,0,176,55,173,112,168,144,0,144]),
 (4,[235,0,315,0,309,64,306,144,221,144,228,72]),
 (4,[456,0,500,0,500,144,450,144])])]
def main():
    p=argparse.ArgumentParser();p.add_argument("--activate",action="store_true");a=p.parse_args()
    staged=ROOT/"dataset/staging_tif_roads"
    if not staged.exists():
        staged.mkdir()
        records=[]
        for name,split,x,y,w,h,objects in WINDOWS:
            images=staged/"images"/split;labels=staged/"labels"/split
            images.mkdir(parents=True,exist_ok=True);labels.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/"reports/improvement_v5/road_candidates"/(name+".png"),images/(name+".png"))
            txt="".join(str(c)+" "+" ".join(f"{z/(w if i%2==0 else h):.8f}" for i,z in enumerate(points))+"\n" for c,points in objects)
            file=labels/(name+".txt");file.write_text(txt,encoding="utf8");parse_label(file,range(5))
            records.append(dict(tile=name,split=split,x=x,y=y,width=w,height=h,review="Manually traced road and grass; cast shadows included in lawn. At least 160px from existing tests."))
        (staged/"data.yaml").write_text(yaml.safe_dump(dict(names=NAMES,train="images/train",val="images/val")))
        with (staged/"windows.csv").open("w",newline="",encoding="utf8") as fp:
            wr=csv.DictWriter(fp,fieldnames=records[0]);wr.writeheader();wr.writerows(records)
    if a.activate:
        dest=SOURCES/"tif_roads"
        if dest.exists():raise FileExistsError(dest)
        build(candidate=staged.rename(staged.with_name("tif_roads")))
        staged=ROOT/"dataset/tif_roads"
        if staged.resolve().parent!=ROOT/"dataset":raise ValueError("Unexpected stage")
        staged.rename(dest)
        build()
    print(staged,flush=True)
if __name__=="__main__":main()
