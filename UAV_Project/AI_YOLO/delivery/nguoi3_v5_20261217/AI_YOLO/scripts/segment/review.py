"""Create a local visual QA sheet from the labeled project snapshot. No server required."""
import csv
import html
from pathlib import Path
from urllib.parse import quote
from datasets import build, NAMES, ROOT

COLORS = ["#f43f5e", "#0ea5e9", "#16a34a", "#f59e0b", "#b5e033"]


def main():
    version = build().parent
    page = ROOT/"reports"/f"review_{version.name}.html"
    page.parent.mkdir(exist_ok=True)
    tiles = []
    with (version/"manifest.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            split, image = row["split"], row["image"]
            url = "../" + quote((version/"images"/split/image).relative_to(ROOT).as_posix())
            label = version/"labels"/split/(Path(image).stem+".txt")
            outlines=[]
            for line in label.read_text(encoding="utf8").splitlines():
                c,*xy=line.split()
                color = COLORS[int(c)]
                coords = " ".join(str(float(v)*1000) for v in xy)
                outlines.append(f'<polygon fill="{color}" stroke="{color}" points="{coords}"><title>{NAMES[int(c)]}</title></polygon>')
            counts = " · ".join(f'{n} {row[n]}' for n in NAMES if int(row[n]))
            tiles.append(f'<figure><a href="{url}"><img src="{url}" alt="{html.escape(image)}"><svg viewBox="0 0 1000 1000" preserveAspectRatio="none">{"".join(outlines)}</svg></a><figcaption>{split} · {html.escape(image)}<br>{counts}</figcaption></figure>')
    key = " ".join(f'<span><i style="background:{c}"></i>{name}</span>' for name,c in zip(NAMES,COLORS))
    page.write_text(f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rà nhãn YOLO · {version.name}</title>
<style>
body{{margin:0;background:#f6f8fa;color:#182a36;font:15px system-ui}}
header{{position:sticky;top:0;background:white;padding:14px 3vw;z-index:2;border-bottom:1px solid #dce0e5}}
h1{{font-size:20px;margin:0 0 8px}}i{{display:inline-block;width:12px;height:12px;margin-right:4px;border-radius:50%}}
span,label{{display:inline-block;margin-right:18px}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:20px;padding:20px 3vw}}
figure{{margin:0}}a{{position:relative;display:block}}img{{display:block;width:100%}}svg{{position:absolute;inset:0;width:100%;height:100%;fill-opacity:.25;stroke-width:4}}
figcaption{{font-size:13px;overflow-wrap:anywhere;padding:7px 0}}body:has(#mask:not(:checked)) svg{{display:none}}
</style><header><h1>Rà nhãn mẫu · {version.name} · {len(tiles)} ảnh</h1>
<label><input type="checkbox" checked id="mask">Hiện nhãn</label>{key}</header>
<main>{"".join(tiles)}</main></html>""",encoding="utf8")
    print(page)


if __name__=="__main__":
    main()
