"""Build a factual Vietnamese report from frozen V4/V5 evaluation and export artifacts."""
import csv,json
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from write_handoff_report import table,heading,para,link,fmt,ROOT,NAMES
DEST=ROOT/"delivery/nguoi3_v5_20261217"
BASE=ROOT/"reports/improvement_v5"

VI=["Nhà","Xe","Tán cây","Đường","Cỏ"]
LABELS={"val11":"Validation cố định, 11 ô","mixed16":"Test hỗn hợp, 16 ô","flood9":"Test FloodNet nội bộ, 9 ô","tif7":"Test TIF cũ, 7 ô","audit11":"TIF bổ sung, 11 ô"}
def main():
    selected=json.loads((BASE/"selection.json").read_text())
    bench=json.loads((BASE/"benchmark.json").read_text())
    final=json.loads((BASE/"final_output.json").read_text())
    output=Path(final["output"])
    meta=json.loads((output/"metadata.json").read_text(encoding="utf8"))
    checked=json.loads((output/"checks.json").read_text())
    cleanup=json.loads((BASE/"cleanup_done.json").read_text(encoding="utf-8-sig"))
    data=json.loads((ROOT/"dataset/segment/versions"/selected["dataset"]/"summary.json").read_text())
    results=bench["results"]
    pixel=list(csv.DictReader((output/"pixel_metrics.csv").open(encoding="utf-8-sig")))
    targets=results['V5']['tif7']['classes']
    summary=["# V5, cải thiện nhà, đường và cỏ","",f"Bộ dữ liệu {selected['dataset']}, imgsz {selected['imgsz']}. Checkpoint `{selected['name']}`, SHA-256 `{selected['weights_sha256']}`.",
             "",f"Trên 7 ô TIF cố định, Mask AP50 nhà {fmt(targets['building']['mask_AP50'])}, đường {fmt(targets['road']['mask_AP50'])}, cỏ {fmt(targets['grass']['mask_AP50'])}. {'Đã' if bench['target_status']['tif7'] else 'Chưa'} đạt đầy đủ mốc trên tập này. Mốc không được hạ để chốt bản bàn giao.",
             "","| Tập | V4 box mAP50 | V5 box | V4 mask mAP50 | V5 mask | Đạt đầy đủ mốc |","|---|---:|---:|---:|---:|---|"]
    for name,label in LABELS.items():
        a=results["V4"][name]["metrics"];b=results["V5"][name]["metrics"]
        summary.append(f"| {label} | {fmt(a['metrics/mAP50(B)'])} | {fmt(b['metrics/mAP50(B)'])} | {fmt(a['metrics/mAP50(M)'])} | {fmt(b['metrics/mAP50(M)'])} | {'Đạt' if bench['target_status'][name] else 'Chưa đạt'} |")
    summary+=["","Mốc gồm mAP50 khung và mặt nạ từ 0,60, AP50 mỗi lớp từ 0,50. Đây là mục tiêu thực hành đã trao đổi, chưa có thang nghiệm thu do giảng viên cung cấp.",
              "","| Lớp trên 7 ô TIF cố định | V4 box AP50 | V5 box | V4 mask AP50 | V5 mask |","|---|---:|---:|---:|---:|"]
    for n,v in zip(NAMES,VI):
        a=results["V4"]["tif7"]["classes"][n];b=results["V5"]["tif7"]["classes"][n]
        summary.append(f"| {v} | {fmt(a['box_AP50'])} | {fmt(b['box_AP50'])} | {fmt(a['mask_AP50'])} | {fmt(b['mask_AP50'])} |")
    summary += ["","Các lớp còn dưới mốc AP50 0,50, ghi theo chỉ số gốc trước làm tròn.",""]
    for name,label in LABELS.items():
        missing=[f"{n} {head} {r[key]:.6f}" for n,r in results['V5'][name]['classes'].items() for head,key in [('box','box_AP50'),('mask','mask_AP50')] if r[key]<.5]
        summary.append(f"- {label}, "+(", ".join(missing) if missing else "AP50 các lớp đạt mốc"))
    summary += ["","| Tập | V4 box detection gốc | V5 box detection gốc |","|---|---:|---:|"]
    for name,label in LABELS.items():
        summary.append(f"| {label} | {fmt(bench['native_results']['V4'][name]['metrics']['metrics/mAP50(B)'])} | {fmt(bench['native_results']['V5'][name]['metrics']['metrics/mAP50(B)'])} |")
    summary += ["","| IoU pixel trên 18 ô TIF | V4 | V5 | Confidence V5 |","|---|---:|---:|---:|"]
    for n,v in zip(NAMES,VI):
        values=[next(float(r['pixel_IoU']) for r in pixel if r['model']==model and r['split']=='combined18' and r['category']==n) for model in ('V4','V5')]
        summary.append(f"| {v} | {fmt(values[0])} | {fmt(values[1])} | {fmt(selected['class_thresholds'][n])} |")
    summary += ["","V5 chưa tốt hơn V4 trên mọi tiêu chí. IoU pixel đường và cỏ của bản xuất toàn TIF còn giảm, dù AP trên 7 ô TIF tăng. V4 dùng confidence 0,25, V5 dùng ngưỡng riêng chọn trên validation. Giữ baseline_v4.pt để đối chứng hoặc chạy lại. Không xem gói bàn giao kỹ thuật là xác nhận đã đạt đầy đủ ngưỡng chất lượng."]
    summary+=["",f"Đã xóa {cleanup['bytes']/1048576:.1f} MiB theo danh sách cleanup_done.json. Dữ liệu gốc, TIF, môi trường Python, phần việc chung và các checkpoint đối chứng được giữ.",
              "","Box AP trong bảng đo khung bao lấy từ mặt nạ như CSV bàn giao. Chỉ số box của nhánh detection gốc được giữ riêng trong benchmark.json, trường native_results. Mask AP và nhãn giữ nguyên.",
              "","Test giữ nguyên ảnh và nhãn. Trọng số và imgsz được chọn bằng validation. TIF là đánh giá phát triển cùng địa điểm, các ô TIF học/val bổ sung không giao với ô kiểm thử và có khoảng cách ít nhất 160 pixel. Kết quả không chứng minh hiệu năng ở địa điểm mới.",
              "","Nhãn vẫn gồm nhãn phác và nhãn quy đổi từ semantic. Đa giác mới giữ lỗ, nhưng các tán nối nhau có thể vẫn gộp. Các con số mAP là chỉ số thực nghiệm, không phải phần trăm vật thể nhận đúng."]
    (BASE/"summary.md").write_text("\n".join(summary)+"\n",encoding="utf8")
    DEST.mkdir(parents=True,exist_ok=True)
    doc=Document()
    s=doc.sections[0];s.page_width=Inches(8.5);s.page_height=Inches(11)
    s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
    for name in ("Normal","Title","Heading 1","Heading 2","Footer","Caption"):
        st=doc.styles[name];st.font.name="Times New Roman";st.font.size=Pt(12);st.font.color.rgb=RGBColor(0,0,0)
        fonts=st.element.get_or_add_rPr().find(qn("w:rFonts"))
        if fonts is not None:
            for k in list(fonts.attrib):
                if "Theme" in k:del fonts.attrib[k]
    doc.styles["Normal"].paragraph_format.line_spacing=1.1
    doc.styles["Normal"].paragraph_format.space_after=Pt(6)
    doc.styles["Title"].font.size=Pt(18)
    doc.styles["Heading 1"].font.size=Pt(15)
    doc.styles["Heading 1"].paragraph_format.space_before=Pt(12)
    for e in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):e.set(qn("w:val"),"nil")
    footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");footer._p.append(field)
    doc.add_heading("Bàn giao mô hình nhận diện UAV V5",0)
    para(doc,"Người 3 / AI & Computer Vision / Cập nhật ngày 18 tháng 12 năm 2026")
    passed=[LABELS[n] for n,ok in bench["target_status"].items() if ok]
    focus=results['V5']['tif7']['classes']
    para(doc,f"V5 tiếp tục từ V4. Trên 7 ô TIF cố định, Mask AP50 nhà {fmt(focus['building']['mask_AP50'])}, đường {fmt(focus['road']['mask_AP50'])}, cỏ {fmt(focus['grass']['mask_AP50'])}. Trạng thái đạt đầy đủ mốc của tập này là {'đạt' if bench['target_status']['tif7'] else 'chưa đạt'}. Đã xuất model, dữ liệu có nhãn và kết quả tọa độ để nhóm tiếp nhận, với các giới hạn ghi trong báo cáo.")
    heading(doc,"1. Mục tiêu và phạm vi")
    para(doc,"Mục tiêu thực hành là mAP50 khung và mặt nạ từ 0,60, AP50 từng lớp từ 0,50. Trọng số được chọn bằng validation, ưu tiên AP thấp nhất của nhà, đường và cỏ. Test được giữ nguyên ảnh, nhãn và cách đo để đối chiếu V4/V5.")
    table(doc,["ID","Lớp","Quy ước"],[
        [0,"building","Mái công trình nhìn thấy"],[1,"vehicle","Từng xe, loại bóng"],
        [2,"tree_crown","Tán hoặc cụm tán phân biệt được"],[3,"road","Mặt đường giao thông, loại sân/bãi đỗ/lối riêng"],
        [4,"grass","Mảng cỏ, loại đất canh tác và cây bụi hoang"]],[.4,1.35,4.75])
    heading(doc,"2. Dữ liệu và thay đổi")
    para(doc,f"Bản {selected['dataset']} có {data['images']['train']} ảnh train, {data['images']['val']} val và {data['images']['test']} test. Thêm 91 ô cắt có nhãn từ các ảnh train FloodNet đã có, chủ yếu tăng kích thước mái nhà trong ô và tăng ví dụ đường. Đây là các vùng cắt bổ sung từ cùng ảnh, không phải 91 địa điểm mới.")
    para(doc,"Bổ sung 4 ô train và 3 ô val từ TIF để phân biệt đường, cỏ, bóng đổ và nền sân. Các ô này cách 18 ô kiểm thử TIF cũ ít nhất 160 pixel. Chuyển mặt nạ mới sang đa giác có giữ lỗ để hạn chế nhãn cỏ phủ qua công trình hoặc sân.")
    para(doc,"Đã thử ba lượt tinh chỉnh trên CPU với 35, 20 và 15 epoch. Các lượt dùng cùng năm lớp, ưu tiên validation để chọn model. Cấu hình, lấy mẫu và nhật ký từng lượt nằm trong training của gói.")
    p=para(doc,"Ảnh FloodNet theo ")
    link(p,"nguồn BinaLab","https://github.com/BinaLab/FloodNet-Supervised_v1.0")
    p.add_run(". Boruszyn do Andrew Zaborowski chụp, ghi công OpenStreetMap-PL theo CC BY 3.0. Thông báo nguồn, biến đổi và giấy phép được giữ cùng gói.")
    doc.add_page_break()
    heading(doc,"3. So sánh V4 và V5")
    para(doc,f"Đo cùng imgsz {selected['imgsz']}, batch 4 và cùng nhãn. Kích thước mạng và checkpoint được chọn trên validation {data['images']['val']} ô. Bảng test giữ nguyên, chỉ dùng sau khi chốt. Trạng thái đạt dùng chỉ số gốc trước làm tròn. AP và mAP không phải phần trăm số vật thể được nhận đúng.")
    native=bench['native_results']
    para(doc,f"Box AP trong bảng đo khung bao mặt nạ, theo quy ước CSV và áp dụng giống nhau cho V4/V5. Nhánh detection gốc trên 7 ô TIF có box mAP50 V4 {fmt(native['V4']['tif7']['metrics']['metrics/mAP50(B)'])}, V5 {fmt(native['V5']['tif7']['metrics']['metrics/mAP50(B)'])}. Số đầy đủ ở native_results của benchmark.json. Mask AP và nhãn giữ nguyên.")
    table(doc,["Tập","V4 box","V5 box","V4 mask","V5 mask","Đạt mốc"],[
        [label,*[fmt(results[model][name]["metrics"][key]) for key in ("metrics/mAP50(B)","metrics/mAP50(M)") for model in ("V4","V5")],
         "Đạt" if bench["target_status"][name] else "Chưa"]
        for name,label in LABELS.items()],[2.45,.8,.8,.8,.8,.85])
    table(doc,["Lớp trên 7 ô TIF","V4 mask AP50","V5 mask AP50"],[
        [v,fmt(results["V4"]["tif7"]["classes"][n]["mask_AP50"]),fmt(results["V5"]["tif7"]["classes"][n]["mask_AP50"])]
        for n,v in zip(NAMES,VI)],[2.5,2,2])
    m=results["V5"]["tif7"]["metrics"]
    para(doc,f"Trên 7 ô TIF, Precision/Recall mặt nạ {fmt(m['metrics/precision(M)'])}/{fmt(m['metrics/recall(M)'])}. mAP50–95 khung {fmt(m['metrics/mAP50-95(B)'])}, mặt nạ {fmt(m['metrics/mAP50-95(M)'])}. Tập nhỏ có 3 nhà, 10 xe, 16 nhãn tán cây, 2 vùng đường và 5 vùng cỏ.")
    para(doc,"Tập FloodNet là phần test nội bộ được chia từ dữ liệu có nhãn, không phải benchmark chính thức. Các ô kiểm thử TIF đã từng được xem khi phát triển mô hình. Có thêm các vùng khác của cùng TIF trong train/val, nên kết quả TIF phản ánh khả năng ở cùng địa điểm.")
    doc.add_page_break()
    heading(doc,"4. Đầu ra tọa độ để tích hợp")
    para(doc,f"TIF có {meta['width']} × {meta['height']} pixel, CRS {meta['source_crs']}. Quét ô {meta['tile_side']} pixel, chồng 25%, kích thước mạng {meta['imgsz']}. Bản xuất cuối có {meta['objects']} vùng dự đoán sau lọc và ghép.")
    table(doc,["Lớp","Số dự đoán","V4 IoU pixel","V5 IoU pixel","Confidence"],[
        [v,meta["counts"].get(n,0),
         *[fmt(next(float(r["pixel_IoU"]) for r in pixel if r["model"]==model and r["split"]=="combined18" and r["category"]==n)) for model in ("V4","V5")],fmt(meta.get("class_confidence_thresholds",{}).get(n,meta["confidence_threshold"]))]
        for n,v in zip(NAMES,VI)],[1.6,1,1.35,1.35,1.2])
    para(doc,"Ngưỡng V5 chọn bằng IoU pixel, lưới 0,05–0,85, bước 0,025. Đường/cỏ dùng 4 ô validation TIF có cả nền cây bụi, các lớp khác dùng toàn bộ 15 ảnh validation. TIF dùng cùng ngữ cảnh ô quét như triển khai. V4 dùng confidence 0,25. Cấu hình lọc không thay đổi AP.")
    para(doc,"IoU pixel đo trên 18 ô TIF và được báo cáo riêng với AP đối tượng. Số dự đoán là số vùng mô hình sinh ra. Các tán có thể bị gộp hoặc tách. Phần ngoài năm lớp là nền, không khẳng định đó là một bản đồ phân loại đất trống đầy đủ.")
    para(doc,"IoU đường và cỏ của bản xuất này giảm so với V4. Vì vậy V5 chưa tốt hơn toàn diện, vẫn giữ baseline_v4.pt để chạy đối chứng. Bàn giao kỹ thuật chưa đồng nghĩa nghiệm thu chất lượng mô hình.")
    table(doc,["Tệp trong results","Người nhận sử dụng"],[
        ["detections.csv","ID, lớp, confidence, khung pixel toàn ảnh, ô chính và offset"],
        ["boxes.geojson","Lớp khung bao trên bản đồ"],
        ["detections.geojson","Lớp mặt nạ, có thể nhiều phần và có lỗ"],
        ["kiem_tra.html, base.jpg","Trang xem ngoại tuyến"],
        ["metadata.json, checks.json","Tham số, mã băm và kiểm tra tọa độ"]],[2.2,4.3])
    para(doc,"Khung CSV đã nằm trên raster gốc, không cộng offset thêm lần nữa. Pixel bắt đầu ở góc trên trái, x sang phải và y xuống dưới. GeoJSON dùng WGS84 theo thứ tự kinh độ, vĩ độ. Bật một trong hai lớp khung/mặt nạ để tránh nhân đôi đối tượng.")
    para(doc,f"Đã kiểm tra {checked['valid_geojson_features']} hình học, khớp ID/CSV và sai số đổi ngược dưới 0,0001 pixel. GPS camera xác nhận đúng khu vực. Độ chính xác định vị thực tế vẫn cần điểm khống chế độc lập.")
    doc.add_page_break()
    heading(doc,"5. Chạy lại và nâng cấp")
    para(doc,"Giải nén toàn bộ gói. Mở BAT_DAU.md để xem các lệnh và mở results/kiem_tra.html để tra đối tượng. Gói chỉ giữ một bản ảnh trong dataset/segment/sources. Lệnh check tạo lại snapshot từ nguồn có nhãn. Không kèm TIF gốc, bộ ảnh UAV gốc hoặc môi trường .venv.")
    para(doc,"Trong AI_YOLO, chạy .\\run.ps1 -Action check. Dự đoán bằng .\\run.ps1 -Action infer -Source 'D:\\data\\site.tif'. Có thể truyền -PythonPath nếu dùng môi trường riêng. Trọng số và kích thước mạng mặc định theo weights/best.pt và best.json.")
    para(doc,"Bộ mới cần ảnh RGB và nhãn đầy đủ năm lớp, định dạng YOLO polygon hoặc CVAT for images. Dùng .\\run.ps1 -Action import -DatasetName campus_02 -Source 'D:\\data\\campus_02.zip', rà nhãn rồi chạy -Action train. Chia địa điểm trước khi cắt ô. Giữ test ổn định và tạo run mới cho mỗi lần thử.")
    heading(doc,"6. Dọn project và giới hạn")
    para(doc,f"Đã xóa {cleanup['bytes']/1048576:.1f} MiB theo cleanup_done.json, gồm ảnh FloodNet không dùng, bản nháp, cache và gói cũ đã có bản thay thế kiểm tra được. Giữ ảnh UAV gốc, TIF, WebODM, môi trường Python, nguồn nhãn, checkpoint đối chứng và báo cáo lịch sử V4.")
    para(doc,"Nhãn vẫn gồm nhãn phác và nhãn xấp xỉ từ semantic, chưa có người thứ hai xác nhận. Tán cây nối nhau có thể gộp. Các lớp bề mặt có thể nhầm tại vùng che khuất hoặc khác mùa. Các kết quả trên mẫu nhỏ chưa chứng minh chất lượng ở địa điểm mới.")
    para(doc,"Để nâng tiếp lớp cỏ, ưu tiên nhãn được rà độc lập tại mép đường, bóng cây và đất canh tác. Cần thêm các khu vực kiểm thử riêng. Ba lượt tinh chỉnh chưa đủ để khẳng định đã đạt mốc trên mọi lớp hoặc ảnh mới.")
    para(doc,"Trang HTML được kiểm tra cấu trúc và tệp liên quan, chưa kiểm thử tương tác bằng trình duyệt. Gói được chạy trên môi trường Python hiện có, chưa thử cài mới trên máy khác. requirements.txt và environment.json ghi cấu hình đã sử dụng.")
    p=para(doc,"FloodNet được công bố theo ")
    link(p,"CDLA Permissive 1.0","https://cdla.dev/permissive-1-0/")
    p.add_run(". Giữ DATA_SOURCES.md và thư mục licenses khi bàn giao hoặc chia sẻ.")
    doc.add_page_break()
    heading(doc,"7. Ảnh kết quả V5")
    para(doc,"Nhà màu hồng, xe xanh dương, cây xanh đậm, đường cam và cỏ xanh nhạt. Mở ảnh gốc hoặc trang kiểm tra để xem các đối tượng nhỏ.")
    doc.add_picture(str(output/"preview.jpg"),width=Inches(5.55))
    doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.core_properties.title="Bàn giao mô hình nhận diện UAV V5"
    doc.core_properties.author="Nhóm bài tập lớn Xử lý ảnh"
    path=DEST/"BAO_CAO_NGUOI_3_V5.docx";doc.save(path);print(path)
if __name__=="__main__":main()
