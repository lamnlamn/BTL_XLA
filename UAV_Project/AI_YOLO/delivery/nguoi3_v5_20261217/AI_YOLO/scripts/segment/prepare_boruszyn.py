"""Recreate selected photo windows. Coordinates refer to stored pixels, before EXIF rotation."""
import csv
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PHOTO = ROOT.parent / "reference/odm_boruszyn_kap-master/images"
OUTPUT = ROOT / "dataset/segment/sources/boruszyn"
# Triples on the 1536 px overview: left, top, side. Same physical zone stays in one split.
TRAIN = {
    4951: [(333,365,284), (160,18,248), (379,10,282), (632,82,292),
           (30,625,300), (315,680,310), (680,345,287), (26,276,256)],
    4946: [(625,211,270), (800,160,300), (1000,0,300), (932,250,300),
           (1165,95,287), (218,74,300), (250,415,320), (55,775,360)],
    4964: [(735,155,328), (939,5,365), (1200,30,330), (68,46,385),
           (365,499,360), (726,400,310)],
}
VAL = {4951: [(980,470,270), (1255,470,268), (1060,747,295), (1360,743,176)]}

def main():
    rows = []
    for split, zones in [('train', TRAIN), ('val', VAL)]:
        for photo, windows in zones.items():
            with Image.open(PHOTO / f"img_{photo}.jpg") as src:
                if src.size != (4608, 3456):
                    raise ValueError(f"Unexpected dimensions for {photo}")
                for n, (left, top, size) in enumerate(windows):
                    x, y, w = 3*left, 3*top, 3*size
                    if x+w > src.width or y+w > src.height:
                        raise ValueError((photo, x,y,w))
                    key = f"b{photo}_{n+1:02d}" if split == 'train' else f"v{photo}_{n+1:02d}"
                    out = OUTPUT / "images" / split / (key+".png")
                    out.parent.mkdir(exist_ok=True, parents=True)
                    if not out.exists():
                        src.crop((x,y,x+w,y+w)).resize((512,512),Image.Resampling.LANCZOS).save(out)
                    rows.append((key, split, photo, x,y,w))
    with (OUTPUT/"windows.csv").open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['tile','split','photo','x_raw','y_raw','side_raw'])
        writer.writerows(rows)
    print(len(rows), "windows in", OUTPUT)

if __name__ == "__main__":
    main()
