"""Render each handoff PDF page for visual inspection with the bundled Python runtime."""
import json
from pathlib import Path
import pypdfium2 as pdfium
root=Path(__file__).resolve().parents[2]
document=root/"delivery/nguoi3_v5_20261217/BAO_CAO_NGUOI_3_V5.pdf"
out=root/"reports/improvement_v5/document_render"
out.mkdir(parents=True,exist_ok=True)
pdf=pdfium.PdfDocument(str(document))
pages=[]
for i,page in enumerate(pdf):
    image=page.render(scale=1.5).to_pil()
    target=out/f"page_{i+1}.png"
    image.save(target)
    text=page.get_textpage().get_text_range()
    (out/f"page_{i+1}.txt").write_text(text,encoding="utf8")
    pages.append(dict(page=i+1,image=str(target),characters=len(text)))
(out/"pages.json").write_text(json.dumps(pages,indent=2))
print(pages)
