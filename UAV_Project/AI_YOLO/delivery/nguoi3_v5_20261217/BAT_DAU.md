# Bàn giao Người 3, phiên bản V5

Xem [báo cáo Word](BAO_CAO_NGUOI_3_V5.docx), [bản PDF](BAO_CAO_NGUOI_3_V5.pdf) và [bảng so sánh V4/V5](evaluation/summary.md). Bảng kết quả ghi riêng những tập đạt hoặc chưa đạt các mốc, để nhóm sử dụng đúng phạm vi.

Trên 7 ô TIF cố định, Mask AP50 của nhà tăng từ 0,484 lên 0,916, đường từ 0,450 lên 0,667 và cỏ từ 0,272 lên 0,356. Cỏ còn dưới mốc 0,50, nên chưa thể coi mô hình đạt đầy đủ mục tiêu chất lượng. Các chỉ số trên 11 ô TIF bổ sung có giảm ở một số lớp, xem đầy đủ bảng đánh giá. Gói sẵn để nhóm tiếp nhận model, dữ liệu và đầu ra kỹ thuật, với giới hạn chất lượng nêu rõ.

V5 chưa tốt hơn V4 trên mọi tiêu chí. IoU pixel đường/cỏ trên 18 ô TIF của bản xuất còn giảm. Giữ weights/baseline_v4.pt trong gói để đối chứng. Báo cáo cập nhật ngày 18/12/2026, tên thư mục giữ ngày các lượt train 17/12 để truy xuất lịch sử.

Mốc đã trao đổi là mAP50 khung và mặt nạ từ 0,60, AP50 mỗi lớp từ 0,50. Những mốc này là mục tiêu thực hành. Chưa có tiêu chí nghiệm thu do giảng viên cung cấp. mAP không phải phần trăm số vật thể nhận đúng.

## Dữ liệu và kết quả

- [Trang xem nhận diện](results/kiem_tra.html) dùng base.jpg cùng thư mục. Có thể đổi khung/mặt nạ, bật lớp và chọn đối tượng theo ID.
- [Ảnh khung](results/boxes.jpg), [ảnh mặt nạ](results/preview.jpg) và [CSV toàn ảnh](results/detections.csv) có sẵn để đối chiếu.
- [Trang rà nhãn](AI_YOLO/reports/review.html) đọc trực tiếp các ảnh nguồn, sử dụng được trước khi tạo snapshot.
- [Thông tin nguồn và biến đổi](AI_YOLO/DATA_SOURCES.md), provenance và licenses được giữ cùng gói.
- evaluation/benchmark.json ghi số liệu đầy đủ và evaluation/selection.json ghi cách chọn checkpoint bằng validation.
- evaluation/cleanup_done.json ghi các tệp đã dọn.

Đầu ra là dự đoán của mô hình, có thể còn nhầm hoặc bỏ sót. Các ô TIF là kiểm tra phát triển cùng địa điểm. Phần TIF dùng để học và validation được giữ ngoài các ô kiểm thử, nhưng bộ mẫu nhỏ chưa chứng minh khả năng ở địa điểm mới. Nhãn phác và nhãn đổi từ semantic chưa được người thứ hai xác nhận.

## Bàn giao cho Người 2

detections.csv có khung theo pixel toàn raster. x_min, y_min, x_max và y_max đã cộng offset. Không cộng x_offset/y_offset thêm lần nữa. Gốc nằm ở góc trên trái, x sang phải, y xuống dưới. tile_name là ô chính, tiles là các ô cùng đóng góp.

boxes.geojson là đa giác khung bao. detections.geojson là đa giác mặt nạ, có thể nhiều phần hoặc có lỗ. Cả hai dùng WGS84 theo thứ tự kinh độ, vĩ độ, cùng object_id với CSV. Chọn một loại để hiển thị, tránh nhân đôi đối tượng.

Đường và cỏ được gộp theo vùng liên thông. Confidence của vùng là mức cao nhất từ các ô góp phần. Kiểm tra tọa độ xác nhận tính nhất quán của phép đổi pixel/GPS, chưa thay thế điểm đo thực địa.

Ngưỡng confidence V5 được hiệu chỉnh bằng IoU pixel trên validation, lưới 0,05–0,85 với bước 0,025. Đường/cỏ dùng bốn ô validation TIF có cả nền cây bụi, các lớp khác dùng toàn bộ 15 ảnh validation. Dự đoán TIF dùng ngữ cảnh ô quét giống triển khai. Các ngưỡng dùng để lọc bản xuất, không thay đổi AP. Box AP của khung bao mặt nạ và box AP từ nhánh detection gốc được báo cáo riêng trong benchmark.json.

## Chạy lại

Gói không kèm TIF gốc hoặc môi trường .venv. Dùng lại môi trường Python của dự án trên máy hiện tại. Trên máy khác cần Python 3.13 và các gói trong requirements.txt, với bộ wheel phù hợp. environment.json ghi các phiên bản thực tế đã chạy.

Trong thư mục AI_YOLO của dự án gốc hoặc bản giải nén, chạy các lệnh sau.

~~~powershell
.\run.ps1 -Action check
.\run.ps1 -Action test
.\run.ps1 -Action infer -Source "D:\data\orthomosaic_cog.tif"
~~~

Lệnh check tạo lại snapshot từ nguồn có nhãn và kiểm tra cặp ảnh/TXT, lớp, tọa độ polygon và trùng pixel. ZIP chỉ lưu một bản của mỗi ảnh nguồn để giảm dung lượng.

Nếu dùng môi trường Python riêng, thêm -PythonPath.

~~~powershell
.\AI_YOLO\run.ps1 -Action check -PythonPath ".\.venv\Scripts\python.exe"
.\AI_YOLO\run.ps1 -Action infer -Source "D:\data\site.tif" -PythonPath ".\.venv\Scripts\python.exe"
~~~

Ảnh cần là GeoTIFF RGB/RGBA uint8 có CRS. Mỗi lần inference tạo thư mục outputs/segment mới. Trọng số ở weights/best.pt, cấu hình kích thước mạng ở best.json. Có thể chỉ định -ImageSize để thử cấu hình khác, cần đánh giá trên validation trước khi dùng chính thức.

## Thêm dữ liệu và train tiếp

Bộ mới cần nhãn đầy đủ năm lớp building, vehicle, tree_crown, road và grass, định dạng YOLO polygon hoặc CVAT for images. Bộ chỉ có ảnh hoặc chỉ gán một phần đối tượng cần được hoàn thiện nhãn trước khi nhập. TXT rỗng chỉ dành cho ảnh nền đã kiểm tra.

~~~powershell
.\run.ps1 -Action import -DatasetName campus_02 -Source "D:\data\campus_02.zip"
.\run.ps1 -Action check
.\run.ps1 -Action train -Epochs 20
~~~

Rà trang nhãn trong reports sau khi nhập. Chia địa điểm trước khi cắt ô, giữ các ảnh chồng lấn và cùng vật thể trong một tập. Giữ nguyên test để so sánh giữa các lần chạy.

train tinh chỉnh từ trọng số hiện có trên các nguồn cũ và mới, tạo run mới và không tự thay weights/best.pt. So sánh AP từng lớp và lỗi trực quan trên validation trước khi chọn checkpoint. Nếu cần tiêu chí chọn tập trung nhà, đường và cỏ, xem train_focus_v5.py và các tệp cấu hình trong training.

Nếu còn các nguồn tif_lawn và tif_roads, lệnh train mặc định lấy mẫu hai nguồn này bốn lần mỗi epoch. Có thể đổi bằng -RepeatSource để phù hợp bộ dữ liệu mới.

Khi bị ngắt, dùng last.pt chưa kết thúc và đúng phiên bản dữ liệu.

~~~powershell
.\run.ps1 -Action resume -Weights ".\runs\segment\<ten_run>\weights\last.pt"
~~~

Trang HTML đã được kiểm tra cú pháp và liên kết tệp, chưa kiểm thử tương tác bằng trình duyệt. Bộ bàn giao được kiểm tra trong môi trường Python hiện có, chưa thử cài mới trên máy khác.
