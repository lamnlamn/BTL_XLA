"""Write the Vietnamese Word report and accompanying Markdown from measured artifacts."""
import csv,json
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"reports/evaluation_4d1c202112cd"
DEST=ROOT/"delivery/nguoi3_20261217"
NAMES=["building","vehicle","tree_crown","road","grass"]
VI=["Nhà","Xe","Tán cây","Đường","Cỏ"]
SETS={"val11":"Kiểm định cố định, 11 ô","mixed16":"Kiểm thử hỗn hợp, 16 ô","flood9":"FloodNet nội bộ, 9 ô","tif7":"TIF cũ, 7 ô","audit11":"TIF bổ sung, 11 ô"}

def fmt(v):
    return f"{v:.3f}".replace(".",",")

def link(p,text,url):
    rel=p.part.relate_to(url,RT.HYPERLINK,is_external=True)
    h=OxmlElement("w:hyperlink");h.set(qn("r:id"),rel)
    r=OxmlElement("w:r");rp=OxmlElement("w:rPr")
    color=OxmlElement("w:color");color.set(qn("w:val"),"176453");rp.append(color)
    r.append(rp);t=OxmlElement("w:t");t.text=text;r.append(t);h.append(r);p._p.append(h)

def table(doc,head,rows,widths=None):
    t=doc.add_table(rows=1,cols=len(head))
    t.autofit=False
    tw=t._tbl.tblPr.find(qn("w:tblW"))
    tw.set(qn("w:type"),"dxa");tw.set(qn("w:w"),"9360")
    if widths:
        for c,w in zip(t.columns,widths):
            c.width=Inches(w)
    for cell,text in zip(t.rows[0].cells,head):
        cell.text=text
        cell._tc.get_or_add_tcPr().append(OxmlElement("w:shd"))
        cell._tc.tcPr[-1].set(qn("w:fill"),"E8ECEE")
        for r in cell.paragraphs[0].runs:
            r.bold=True
    pr=t.rows[0]._tr.get_or_add_trPr()
    pr.append(OxmlElement("w:tblHeader"))
    for vals in rows:
        cells=t.add_row().cells
        for c,text in zip(cells,vals):
            c.text=str(text)
    for row in t.rows:
        if widths:
            for c,w in zip(row.cells,widths):
                c.width=Inches(w)
        prop=row._tr.get_or_add_trPr();prop.append(OxmlElement("w:cantSplit"))
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(4)
                p.paragraph_format.space_before=Pt(4)
                for r in p.runs:r.font.size=Pt(10.5)
            tcPr=c._tc.get_or_add_tcPr()
            borders=OxmlElement("w:tcBorders")
            for side in ("top","left","bottom","right"):
                e=OxmlElement("w:"+side);e.set(qn("w:val"),"single");e.set(qn("w:sz"),"4");e.set(qn("w:color"),"D9D9D9");borders.append(e)
            tcPr.append(borders)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

def heading(doc,text):
    doc.add_heading(text,1)

def para(doc,text):
    return doc.add_paragraph(text)

def main():
    info=json.loads((BASE/"final_output.json").read_text())
    selection=json.loads((BASE/"selection.json").read_text())
    chosen=selection["chosen"]
    output=Path(info["output"])
    meta=json.loads((output/"metadata.json").read_text(encoding="utf8"))
    checks=json.loads((output/"checks.json").read_text())
    summary=json.loads((ROOT/"dataset/segment/versions"/info["version"]/"summary.json").read_text())
    metrics={m:json.loads((BASE/m/"summary.json").read_text())["results"] for m in ("V2","V3","V4")}
    pixel=list(csv.DictReader((output/"pixel_metrics.csv").open(encoding="utf-8-sig")))
    DEST.mkdir(parents=True,exist_ok=True)
    doc=Document()
    s=doc.sections[0]
    s.page_width=Inches(8.5);s.page_height=Inches(11)
    s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
    for name in ("Normal","Title","Subtitle","Heading 1","Heading 2","Header","Footer","Caption"):
        style=doc.styles[name];style.font.name="Times New Roman";style.font.color.rgb=RGBColor(0,0,0)
        rf=style.element.get_or_add_rPr()
        fonts=rf.find(qn("w:rFonts"))
        if fonts is not None:
            for attr in list(fonts.attrib):
                if "Theme" in attr:
                    del fonts.attrib[attr]
        style.font.size=Pt(12)
    doc.styles["Normal"].paragraph_format.line_spacing=1.1
    doc.styles["Normal"].paragraph_format.space_after=Pt(6)
    doc.styles["Title"].font.size=Pt(18)
    doc.styles["Heading 1"].font.size=Pt(15)
    doc.styles["Heading 1"].paragraph_format.space_before=Pt(12)
    doc.styles["Heading 1"].paragraph_format.space_after=Pt(6)
    for e in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):e.set(qn("w:val"),"nil")
    footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");footer._p.append(field)

    doc.add_heading("Bàn giao mô hình nhận diện UAV",0)
    para(doc,"Người 3 / Module 2 / Cập nhật ngày 17 tháng 12 năm 2026")
    para(doc,f"Đã hoàn thiện bộ mã, trọng số được chọn, dữ liệu có nhãn, đánh giá và đầu ra tọa độ để tích hợp. Phiên bản bàn giao dùng {chosen}. Chất lượng được báo cáo theo từng tập và từng lớp. Các kết quả trên TIF là đánh giá phát triển với nhãn phác, cần được nhóm đối chiếu trước khi nghiệm thu độ chính xác.")
    heading(doc,"1. Phạm vi và đầu ra")
    para(doc,"Người 3 phụ trách chuẩn bị dữ liệu, huấn luyện YOLO, đo kết quả và xuất nhận diện trên ảnh trực giao. Mô hình YOLO26n-seg dự đoán lớp, độ tin cậy, khung bao và mặt nạ. Phân tích phổ, diện tích, backend và giao diện WebGIS thuộc các thành viên phụ trách.")
    table(doc,["ID","Lớp","Quy ước"],[
        ["0","building","Mái công trình nhìn thấy"],
        ["1","vehicle","Từng xe, loại bóng đổ"],
        ["2","tree_crown","Tán hoặc cụm tán phân biệt được"],
        ["3","road","Mặt đường giao thông, loại sân và bãi đỗ"],
        ["4","grass","Mảng cỏ, loại đất canh tác và cây bụi hoang"]],[.35,1.2,4.95])
    para(doc,"Phần ngoài năm lớp là nền. Nền có thể gồm nhiều bề mặt, vì vậy không dùng phần còn lại để khẳng định một bản đồ đất trống đã được phân loại đầy đủ.")
    heading(doc,"2. Dữ liệu đã sử dụng")
    table(doc,["Nguồn","Train","Val","Test"],[
        ["Boruszyn, 3 ảnh gốc","22 ô","4 ô","0"],
        ["FloodNet, 61 ảnh được chọn","67 ô","7 ô","9 ô"],
        ["Nền bổ sung từ TIF","6 ô","1 ô","0"],
        ["TIF có nhãn ban đầu","0","0","7 ô"]],[3.5,1,1,1])
    p=para(doc,"Đã tải 104 ảnh FloodNet và 347 mặt nạ để lựa chọn. Bản học được cắt và đổi nhãn từ ")
    link(p,"nguồn FloodNet của BinaLab","https://github.com/BinaLab/FloodNet-Supervised_v1.0")
    p.add_run(". Nguồn và thông báo thay đổi được giữ trong DATA_SOURCES.md.")

    doc.add_page_break()
    heading(doc,"3. Đánh giá mô hình")
    para(doc,"V2 được học bằng Boruszyn. V3 bổ sung FloodNet và hoàn tất 42 epoch sau khi phục hồi lần chạy bị ngắt ở epoch 33. V4 tinh chỉnh thêm 20 epoch từ V3, dùng ảnh nền tại vùng đích và lấy mẫu Boruszyn, ảnh nền gấp ba lần. Tập V4 có 95 ảnh học duy nhất và 151 lượt lấy mẫu mỗi epoch.")
    para(doc,f"Chọn {chosen} bằng điểm fitness cao nhất trên cùng 12 ô kiểm định ở kích thước mạng 512. Điểm V3 là {fmt(selection['scores']['V3'])}, V4 là {fmt(selection['scores']['V4'])}. Các tập dưới đây được chạy cùng imgsz 512 và batch 4. Giá trị mAP không phải phần trăm vật thể được nhận đúng.")
    table(doc,["Tập","V2 mask\nmAP50","V3 mask\nmAP50","V4 mask\nmAP50"],[
        [label,*[fmt(metrics[m][name]["metrics"]["metrics/mAP50(M)"]) for m in ("V2","V3","V4")]]
        for name,label in SETS.items()],[3.2,1.1,1.1,1.1])
    m=metrics[chosen]["tif7"]["metrics"]
    para(doc,f"Bản chọn trên 7 ô TIF có Precision/Recall khung {fmt(m['metrics/precision(B)'])}/{fmt(m['metrics/recall(B)'])}, mặt nạ {fmt(m['metrics/precision(M)'])}/{fmt(m['metrics/recall(M)'])}. mAP50–95 khung {fmt(m['metrics/mAP50-95(B)'])}, mặt nạ {fmt(m['metrics/mAP50-95(M)'])}.")
    table(doc,["Lớp trên 7 ô TIF","Số nhãn","V2 mask AP50",f"{chosen} mask AP50"],[
        [v,[3,10,16,2,5][i],fmt(metrics["V2"]["tif7"]["classes"][n]["mask_AP50"]),fmt(metrics[chosen]["tif7"]["classes"][n]["mask_AP50"])]
        for i,(n,v) in enumerate(zip(NAMES,VI))],[2.1,.9,1.75,1.75])
    para(doc,"Có thêm 11 ô TIF không giao với 7 ô cũ để kiểm tra đường, đất trống, cây và mái nhà bị che. Các nhãn đều được phác bằng quan sát, chưa có người thứ hai xác nhận. Một số ô từng được xem để phân tích lỗi. Sau đó ảnh nền ở vùng khác của cùng TIF được dùng để tinh chỉnh V4. Vì vậy các chỉ số TIF là kiểm tra phát triển tại cùng địa điểm.")
    para(doc,"Bộ kiểm thử FloodNet nội bộ được tách theo cụm địa điểm, camera cách tập học gần nhất khoảng 1.048 m. Nhãn nguồn là phân lớp pixel, được chuyển thành đối tượng xấp xỉ. Chỉ số này không phải kết quả benchmark FloodNet chính thức.")

    doc.add_page_break()
    heading(doc,"4. Đầu ra trên toàn bộ TIF")
    para(doc,f"Ảnh có kích thước {meta['width']} × {meta['height']} pixel. Quét ô 640 pixel, chồng 25%, suy luận ở imgsz 512, ngưỡng tin cậy 0,25 và lọc mảnh nhỏ hơn 64 pixel vuông. Sau ghép còn {meta['objects']} vùng dự đoán.")
    table(doc,["Lớp","Số vùng dự đoán","IoU pixel trên 18 ô"],[
        [v,meta["counts"].get(n,0),fmt(next(float(r["pixel_IoU"]) for r in pixel if r["model"]==chosen and r["split"]=="combined18" and r["category"]==n))]
        for n,v in zip(NAMES,VI)],[2.4,1.7,2.4])
    para(doc,"Số vùng là đầu ra mô hình. Một cây có thể bị tách, nhiều cây có thể gộp. Đường và cỏ được hợp vùng theo lớp. Lớp cỏ có thể còn phủ nhầm cây bụi, đất trống hoặc công trình. Khung bao được lấy từ vùng mặt nạ sau ghép.")
    table(doc,["Tệp trong results","Nội dung"],[
        ["detections.csv","ID, lớp, confidence, khung pixel toàn ảnh, ô chính, offset và điểm lon/lat"],
        ["boxes.geojson","Đa giác bốn góc khung bao, phù hợp lớp nhận diện trên bản đồ"],
        ["detections.geojson","Đa giác mặt nạ, có thể nhiều phần hoặc có lỗ"],
        ["kiem_tra.html và base.jpg","Trang xem ngoại tuyến, bật lớp và tra ID"],
        ["metadata.json và checks.json","Tham số, mã băm và kiểm tra tọa độ"]],[2.2,4.3])
    para(doc,"x_min, y_min, x_max, y_max đã nằm trên raster gốc, đơn vị pixel ở biên điểm ảnh. Gốc ở góc trên trái, x sang phải và y hướng xuống. Người 2 không cộng x_offset và y_offset lần nữa. tile_name là ô chính, tiles ghi các ô cùng đóng góp.")
    para(doc,f"CRS nguồn {meta['source_crs']}. GeoJSON dùng WGS84 theo thứ tự kinh độ, vĩ độ. Đã kiểm tra {checks['valid_geojson_features']} hình học và sự khớp ID với CSV. Sai số đổi ngược tối đa dưới 0,0001 pixel. Hai TIF có cùng tham chiếu. Cả 87 GPS camera nằm trên vùng ảnh hợp lệ. Kiểm tra này xác nhận khu vực và tính nhất quán của phép đổi tọa độ, chưa thay thế kiểm định bằng điểm đo thực địa.")

    doc.add_page_break()
    heading(doc,"5. Chạy lại và bổ sung dữ liệu")
    para(doc,"Gói ZIP chứa trọng số, mã nguồn, ảnh và nhãn của các phiên bản dữ liệu cần thiết, báo cáo, kết quả và mã băm. Giải nén trước khi sử dụng. Có thể mở results/kiem_tra.html trực tiếp để xem dữ liệu đã xuất. Trang HTML đã được kiểm tra cấu trúc và liên kết tệp, chưa kiểm tra tương tác bằng trình duyệt.")
    para(doc,"Máy hiện tại có môi trường Python 3.13 của AI_YOLO. Máy nhận bàn giao cần cài các gói trong requirements.txt vào môi trường Python tương thích. environment.json ghi đúng phiên bản đã chạy. Bản ZIP không kèm môi trường .venv hoặc ảnh UAV gốc.")
    para(doc,"Trong thư mục AI_YOLO của bản giải nén, chạy kiểm tra bộ dữ liệu bằng .\\run.ps1 -Action check. Để dự đoán ảnh khác, chạy .\\run.ps1 -Action infer -Source 'D:\\data\\site.tif'. Khi dùng môi trường riêng, thêm -PythonPath trỏ đến python.exe của môi trường đó.")
    para(doc,"Để bổ sung dữ liệu, chuẩn bị ảnh RGB và nhãn polygon YOLO đủ năm tên lớp, hoặc CVAT for images XML. Chạy .\\run.ps1 -Action import -DatasetName site_02 -Source 'D:\\data\\site_02.zip'. Xem trang rà nhãn vừa tạo, kiểm tra đủ nhãn và tách địa điểm trước khi cắt ô.")
    para(doc,"Chạy .\\run.ps1 -Action train -Epochs 20 để tinh chỉnh trọng số bàn giao trên toàn bộ nguồn cũ và mới. Chương trình tạo phiên bản dữ liệu và thư mục run mới. So sánh val trước khi chọn trọng số, giữ nguyên test. Nếu ngắt giữa chừng, dùng -Action resume -Weights trỏ đến last.pt chưa hoàn tất.")
    heading(doc,"6. Giới hạn cần ghi khi tổng hợp")
    for text in [
        "Mức mAP50 khoảng 0,60 cho cả khung và mặt nạ, từng lớp khoảng 0,50 chỉ là mục tiêu thực hành đã đề xuất. Chúng không phải tiêu chuẩn do giảng viên cung cấp. Dùng bảng AP từng lớp để xác định còn lớp yếu.",
        "Nhãn Boruszyn, TIF và quy đổi semantic sang instance đều có sai số. Lỗ trong vùng cỏ có thể bị lấp. Những cụm tán cây chưa có ID từng cây cần rà lại nếu báo cáo số cây.",
        "Đầu ra dùng để tích hợp và minh họa khả năng nhận diện. Chưa đủ bằng chứng để xác nhận chất lượng trên khu vực mới, phân loại toàn bộ đất trống hoặc thống kê diện tích chính thức."
    ]:
        para(doc,text)
    p=para(doc,"Giấy phép dữ liệu FloodNet được công bố theo ")
    link(p,"CDLA Permissive 1.0","https://cdla.dev/permissive-1-0/")
    p.add_run(". Ảnh Boruszyn do Andrew Zaborowski chụp, ghi công OpenStreetMap-PL theo CC BY 3.0. Trọng số và phần mềm Ultralytics giữ điều khoản riêng. Xem thông báo nguồn và giấy phép trong gói.")

    doc.add_page_break()
    heading(doc,"7. Ảnh kết quả để đối chiếu")
    para(doc,f"Bản xuất dùng {chosen}. Nhà màu hồng, xe xanh dương, cây xanh đậm, đường cam và cỏ xanh nhạt. Cần phóng to ảnh hoặc mở trang kiểm tra để xem các vật thể nhỏ.")
    doc.add_picture(str(output/"preview.jpg"),width=Inches(5.55))
    p=doc.paragraphs[-1];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.core_properties.title="Bàn giao mô hình nhận diện UAV"
    doc.core_properties.subject="Người 3, Module 2"
    doc.core_properties.author="Nhóm bài tập lớn Xử lý ảnh"
    path=DEST/"BAO_CAO_NGUOI_3.docx";doc.save(path)
    # Concise, directly navigable counterpart for reviewing measured evidence.
    lines=["# Kết quả bổ sung FloodNet và bàn giao Người 3","",
        f"Đã chọn **{chosen}** bằng cùng tập kiểm định 12 ô. Điểm fitness V3 {fmt(selection['scores']['V3'])}, V4 {fmt(selection['scores']['V4'])}.",
        "","[Gói bàn giao](../delivery/nguoi3_20261217/BAT_DAU.md) · [Báo cáo Word](../delivery/nguoi3_20261217/BAO_CAO_NGUOI_3.docx)",
        "","## Dữ liệu",
        "104 ảnh và 347 mặt nạ FloodNet đã tải. Chọn 61 ảnh, tạo 67 ô train, 7 ô val, 9 ô test nội bộ. Thêm 22/4 ô Boruszyn và 6/1 ô nền của TIF. Bản hiện tại có 95 ảnh train, 12 val và 16 test. 11 ô TIF bổ sung nằm riêng để đánh giá phát triển.",
        "","Nguồn FloodNet có nhãn semantic. Các đối tượng được xấp xỉ từ vùng liên thông, có chỉnh quy ước đường. Nhãn phác cần rà lại. Xem [nguồn, giấy phép và biến đổi](../DATA_SOURCES.md).",
        "","## So sánh cùng tập, imgsz 512","","| Tập | V2 mask mAP50 | V3 | V4 |","|---|---:|---:|---:|"]
    for name,label in SETS.items():
        lines.append("| "+" | ".join([label,*[fmt(metrics[m][name]["metrics"]["metrics/mAP50(M)"]) for m in ("V2","V3","V4")]])+" |")
    lines+=["","| Lớp TIF 7 ô | Nhãn | V2 mask AP50 | Bản chọn |","|---|---:|---:|---:|"]
    for i,(n,v) in enumerate(zip(NAMES,VI)):
        lines.append("| "+" | ".join([v,str([3,10,16,2,5][i]),fmt(metrics["V2"]["tif7"]["classes"][n]["mask_AP50"]),fmt(metrics[chosen]["tif7"]["classes"][n]["mask_AP50"])])+" |")
    lines+=["",f"Bản xuất toàn TIF có {meta['objects']} vùng. CSV và hai GeoJSON đã khớp ID, hình học và phép đổi tọa độ.",
        "","| Lớp | Số dự đoán | IoU pixel trên 18 ô |","|---|---:|---:|"]
    for n,v in zip(NAMES,VI):
        iou=next(float(r["pixel_IoU"]) for r in pixel if r["model"]==chosen and r["split"]=="combined18" and r["category"]==n)
        lines.append(f"| {v} | {meta['counts'].get(n,0)} | {fmt(iou)} |")
    lines+=["","Không diễn giải AP là phần trăm số vật thể đúng. Không cộng offset thêm vào khung CSV. Điểm GPS nằm trong vùng mặt nạ theo thứ tự kinh độ, vĩ độ.",
        "","## Phạm vi kết luận",
        "Đã hoàn thiện vật phẩm kỹ thuật để nhóm tích hợp. Độ chính xác vẫn có giới hạn theo từng lớp. TIF đã được xem khi phát triển và có thêm các ô nền của cùng địa điểm trong tập học V4. Các ô kiểm thử không giao với ô học, nhưng kết quả TIF không phải thử nghiệm mù trên địa điểm độc lập.",
        "","Chưa có nhãn được người thứ hai xác nhận. Ranh giới cỏ và cây bụi có thể nhầm. Nhãn cây liên thông có thể gộp nhiều tán, không dùng số vùng để khẳng định số cây thật. Độ chính xác thực địa cần điểm khống chế độc lập.",
        "","Mục tiêu tham khảo mAP50 0,60 và từng lớp 0,50 cần đối chiếu từng bảng. Không gọi mọi lớp đều đạt chỉ dựa vào điểm trung bình.",
        "","[Lựa chọn trọng số](evaluation_4d1c202112cd/selection.json) · [Đánh giá V2](evaluation_4d1c202112cd/V2/summary.json) · [V3](evaluation_4d1c202112cd/V3/summary.json) · [V4](evaluation_4d1c202112cd/V4/summary.json)"]
    (ROOT/"reports/ket_qua_floodnet.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(path)
if __name__=="__main__":
    main()
