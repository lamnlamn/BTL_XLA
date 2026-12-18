"""Download paired samples from the public TorchGeo mirror of FloodNet (CDLA Permissive 1.0)."""
import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import re
import struct
import threading
import time
import zipfile
import zlib
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "dataset/external/floodnet"
URL = "https://huggingface.co/datasets/torchgeo/floodnet/resolve/c5ea256ffb7832d5ae78cda3f4b812521faf32c5/floodnet.zip"
SIZE = 12835218313
local = threading.local()


def block(start, end):
    if not hasattr(local, "session"):
        local.session = requests.Session()
    for attempt in range(4):
        try:
            with local.session.get(URL, headers={"Range":f"bytes={start}-{end}", "Accept-Encoding":"identity"},
                                   timeout=(12,45),stream=True) as response:
                if response.status_code != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{SIZE}":
                    raise ValueError(f"Wrong range or version: {response.status_code} {response.headers.get('Content-Range')}")
                data = response.content
                if len(data) != end-start+1:
                    raise ValueError("Incomplete range")
                return data
        except (requests.RequestException,ValueError) as e:
            if attempt==3:
                raise RuntimeError(f"Cannot fetch {start}-{end}: {type(e).__name__}") from None
            time.sleep(2**attempt)


def index():
    CACHE.mkdir(exist_ok=True,parents=True)
    path = CACHE/"central.bin"
    if not path.exists():
        path.write_bytes(block(SIZE-1048576,SIZE-1))
    class Tail(io.BytesIO):
        origin = SIZE-path.stat().st_size
        def seek(self,n,whence=0):
            return self.origin+super().seek(n-self.origin if whence==0 else n,whence)
        def tell(self):
            return self.origin+super().tell()
    with zipfile.ZipFile(Tail(path.read_bytes())) as z:
        entries=z.infolist()
    return sorted(entries,key=lambda i:i.header_offset)


def unpack(info,data):
    if data[:4]!=b"PK\x03\x04" or info.file_size>32_000_000:
        raise ValueError(info.filename)
    name,extra=struct.unpack_from("<HH",data,26)
    if data[30:30+name].decode("utf8")!=info.filename:
        raise ValueError(info.filename)
    offset=30+name+extra
    raw=data[offset:offset+info.compress_size]
    if info.compress_type==8:
        raw=zlib.decompress(raw,-15)
    elif info.compress_type!=0:
        raise ValueError("Unsupported ZIP compression")
    if len(raw)!=info.file_size or zlib.crc32(raw)!=info.CRC:
        raise ValueError("Checksum failure: "+info.filename)
    return raw


def fetch(group):
    start=group[0][0].header_offset
    last=group[-1][0]
    data=block(start,min(SIZE-1,last.header_offset+last.compress_size+512))
    for info,path in group:
        raw=unpack(info,data[info.header_offset-start:])
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(raw)
    return len(data)


def download(entries,workers=5):
    groups=[]
    for info,path in sorted(entries,key=lambda x:x[0].header_offset):
        if path.exists() and zlib.crc32(path.read_bytes())==info.CRC:
            continue
        if groups:
            prev=groups[-1][-1][0]
            if info.header_offset-prev.header_offset-prev.compress_size<4096 and info.header_offset-groups[-1][0][0].header_offset<6500000:
                groups[-1].append((info,path))
                continue
        groups.append([(info,path)])
    print(len(entries),"requested,",sum(map(len,groups)),"to fetch,",len(groups),"ranges",flush=True)
    total=0
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(fetch,g) for g in groups]
        for n,f in enumerate(cf.as_completed(futures),1):
            total+=f.result()
            if n%5==0 or n==len(groups):
                print(n,len(groups),round(total/1e6,1),"MB",flush=True)


def entries_for(side):
    result={}
    for item in index():
        m=re.fullmatch("floodnet/Train/Labeled/Non-Flooded/"+side+r"/([0-9]+)(?:_lab\.png|\.jpg)",item.filename)
        if m:
            result[int(m[1])]=(item,CACHE/side/Path(item.filename).name)
    assert len(result)==347
    return result


def masks():
    import cv2
    import numpy as np
    import csv
    pairs=entries_for("mask")
    download(pairs.values())
    rows=[]
    for key,(info,file) in sorted(pairs.items()):
        a=cv2.imdecode(np.frombuffer(file.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
        if a.ndim!=2 or a.max()>9:
            raise ValueError((key,a.shape,np.unique(a)[:30]))
        counts=np.bincount(a.ravel(),minlength=10)
        rows.append([key,a.shape[1],a.shape[0],*counts.tolist()])
    with (CACHE/"stats.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["id","w","h","bg","f_building","building","f_road","road","water","tree","vehicle","pool","grass"])
        writer.writerows(rows)
    print("With road, vehicle, grass:",sum(min(r[7],r[10],r[12])>0 for r in rows))


def images():
    import csv
    pairs=entries_for("image")
    entries_mask=entries_for("mask")
    ids=[]
    with (CACHE/"stats.csv").open() as f:
        rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    def score(r):
        return sum(min(1,r[x]/m) for x,m in zip(("building","tree","road","grass","vehicle"),
                                                (400000,400000,600000,500000,14000)))+min(1,r["vehicle"]/35000)
    for r in sorted(rows,key=score,reverse=True):
        key=r["id"]
        if (score(r)<2.4 or r["water"]>2500000 or r["f_road"]>0 or
            any(abs(key-old)<6 for old in ids)):
            continue
        ids.append(key)
        if len(ids)>=120:
            break
    ids=sorted(set(ids) | {6348,6368,6393,6421,6430,6623,6649,6651,6836,6843,6982,6997,7049,7078,7128,
                           7650,7998,8094,8146,8176,8351,9040,9061,9070,9095,9278})
    print("Selected",ids,flush=True)
    download([pairs[i] for i in ids],workers=6)
    files=[item for i in sorted(ids) for item in (pairs[i],entries_mask[i])]
    (CACHE/"provenance.json").write_text(json.dumps(dict(url=URL,files=[
        dict(path=item.filename,bytes=item.file_size,crc32=item.CRC,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for item,p in files]),indent=2),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images",action="store_true")
    args=parser.parse_args()
    if not (CACHE/"stats.csv").exists():
        masks()
    if args.images:
        images()
