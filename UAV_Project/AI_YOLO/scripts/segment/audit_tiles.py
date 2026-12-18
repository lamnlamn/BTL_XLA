"""Generate visual contact sheets for QA and check image locations across data splits."""
from pathlib import Path
import csv
import argparse
from PIL import Image,ImageDraw
from datasets import ROOT, SOURCES
from fetch_floodnet import CACHE

QA=ROOT/"reports"/"qa"
COLORS=["#fe485f","#00d9ff","#009b44","#ff8d00","#edff47"]


def degrees(values):
    return round(sum(float(n)/60**i for i,n in enumerate(values)),6)


def sheet(files,name,side,cols,labels=False):
    QA.mkdir(parents=True,exist_ok=True)
    h=side if labels else side*3//4
    page=Image.new("RGB",(cols*side,((len(files)+cols-1)//cols)*(h+18)),"#14222a")
    locations=[]
    for i,f in enumerate(files):
        x=i%cols*side
        y=i//cols*(h+18)
        with Image.open(f) as im:
            gps=im.getexif().get_ifd(34853)
            if gps and 2 in gps:
                locations.append((f.stem,degrees(gps[2]),-degrees(gps[4]),im.getexif().get(306)))
            im.draft("RGB",(side,h))
            tile=im.resize((side,h))
        if labels:
            file=f.parents[2]/"labels"/f.parent.name/(f.stem+".txt")
            for line in file.read_text(encoding="utf8").splitlines():
                c,*coords=line.split()
                xy=[float(v)*side for v in coords]
                ImageDraw.Draw(tile,"RGBA").polygon(xy,outline=COLORS[int(c)],width=1)
        page.paste(tile,(x,y))
        ImageDraw.Draw(page).text((x+4,y+h),f.parent.name+" "+f.stem,fill="white",font_size=13)
    page.save(QA/(name+".jpg"),quality=92)
    if locations:
        print(locations)
        with (QA/(name+".csv")).open("w",newline="") as fp:
            csv.writer(fp).writerows(locations)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",default="boruszyn")
    p.add_argument("--side",type=int,default=256)
    p.add_argument("--cols",type=int,default=5)
    p.add_argument("--raw",action="store_true")
    args=p.parse_args()
    files=sorted((CACHE/"image").glob("*.jpg"),key=lambda p:int(p.stem)) if args.raw else sorted((SOURCES/args.source/"images").glob("*/*"))
    for n in range(0,len(files),42):
        sheet(files[n:n+42],("raw" if args.raw else args.source)+str(n),args.side,args.cols,not args.raw)
