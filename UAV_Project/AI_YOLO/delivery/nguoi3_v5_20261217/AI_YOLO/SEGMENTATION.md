# YOLO26n-seg của Người 3

Bản bàn giao hiện tại dùng V5, tiếp tục từ V4 và tập trung vào nhà, đường, cỏ. Xem [so sánh V4/V5](../evaluation/summary.md), [cách nâng cấp dữ liệu](HUONG_DAN_NANG_CAP.md) và [gói bàn giao](../BAT_DAU.md). Trọng số được chọn ở weights/best.pt, cấu hình tương ứng ở best.json. Các checkpoint đối chứng vẫn được giữ trong runs/segment.

## Phạm vi

Đầu ra gồm lớp, độ tin cậy, khung bao và mặt nạ đối tượng trên GeoTIFF. Mô hình phục vụ Module 2. Phân tích phổ, tính diện tích và giao diện WebGIS thuộc các thành viên phụ trách.

| ID | Tên | Quy ước |
|---|---|---|
| 0 | building | Mái công trình nhìn thấy |
| 1 | vehicle | Từng xe, loại bóng |
| 2 | tree_crown | Tán cây hoặc cụm tán phân biệt được |
| 3 | road | Mặt đường giao thông, loại sân, bãi đỗ, lối riêng |
| 4 | grass | Mảng cỏ, loại đất canh tác và cây bụi hoang |

Các bề mặt khác là nền. Không có lớp thứ sáu được huấn luyện để phân loại riêng toàn bộ đất trống. Nhãn chuyển từ semantic có thể gộp nhiều cây thành một vùng, nên chưa dùng số vùng dự đoán để xác nhận số cây thật.

## Cách chạy

Mở PowerShell trong thư mục AI_YOLO. Python mặc định là môi trường .venv ở đây, có thể thêm -PythonPath để dùng môi trường khác.

~~~powershell
.\run.ps1 -Action check
.\run.ps1 -Action test
.\run.ps1 -Action infer -Source "..\outputs\orthomosaic_cog.tif"
~~~

Kết quả trong outputs/segment có thư mục riêng cho mỗi lần chạy. GeoTIFF cần RGB/RGBA uint8 và CRS. Bộ suy luận quét ô 640 pixel, chồng 25% và lọc mảnh dưới 64 pixel vuông. Kích thước mạng cùng confidence từng lớp lấy từ best.json đã đo bằng validation. Dùng -ImageSize khi thử kích thước khác và đánh giá lại trước khi chốt. AP trong báo cáo được tính riêng, không phải confidence của một dự đoán.

## Nhập dữ liệu

~~~powershell
.\run.ps1 -Action import -DatasetName campus_02 -Source "D:\data\campus_02.zip"
~~~

- ZIP hoặc thư mục YOLO có đúng một data.yaml, names đủ năm tên lớp. Cho phép đổi thứ tự ID, chấp nhận tree như tên khác của tree_crown. Mỗi nguồn có thể chỉ chứa train để bổ sung dữ liệu học.
- Hỗ trợ images/train cùng labels/train, hoặc train/images cùng train/labels. Tương tự cho val và test, thêm valid/images và valid/labels.
- Mỗi ảnh có TXT cùng tên. Mỗi dòng là class_id rồi các cặp x, y chuẩn hóa trong khoảng 0–1, ít nhất ba đỉnh, không tự cắt. Định dạng detection bốn tọa độ không được nhận.
- Chỉ dùng TXT rỗng cho ảnh nền đã kiểm tra. Các ảnh cần được gán đầy đủ các vật thể của năm lớp, kể cả khi mục đích bổ sung ban đầu chỉ là xe.
- Ảnh RGB, đã xoay đúng chiều, không còn cờ EXIF xoay. Tên ảnh phải duy nhất trong mỗi nguồn, kể cả giữa các tập.
- Các vùng chồng lấn, ảnh chụp cùng vật thể hoặc cùng chuỗi bay cần ở cùng tập. Chương trình chặn trùng pixel chính xác, chưa phát hiện mọi ảnh xoay, chồng lấn hoặc gần giống.
- Nhập CVAT bằng Polygon, định dạng CVAT for images XML/ZIP. Nếu ảnh nằm riêng, dùng add_data.py trực tiếp với --images và --split. Ảnh semantic PNG cần công cụ chuyển đổi và rà lại nhãn, chưa nhập trực tiếp.
- Nguồn trong dataset/segment/sources. Các bản snapshot bất biến trong versions giữ YAML, manifest và bảng tổng hợp. Sửa nhãn ở sources, sau đó tạo bản mới bằng lệnh check.

Xem trang review_<ma>.html trong reports sau nhập. Rà nhãn trước khi huấn luyện.

## Huấn luyện và tiếp tục khi gián đoạn

~~~powershell
.\run.ps1 -Action train -Epochs 20
.\run.ps1 -Action resume -Weights ".\runs\segment\<ten_run>\weights\last.pt"
~~~

train tinh chỉnh từ weights/best.pt trên tất cả nguồn hiện có. Mặc định lấy mẫu tif_lawn và tif_roads bốn lần mỗi epoch nếu các nguồn này tồn tại, nguồn khác một lần. Có thể thay -RepeatSource khi phân bố dữ liệu mới thay đổi. Mỗi lần tạo run riêng, không tự thay trọng số bàn giao. V5 đã thử nhiều cấu hình lấy mẫu, thông số thật của run được chọn nằm trong gói training.

resume yêu cầu checkpoint chưa kết thúc, có optimizer và cùng phiên bản dữ liệu. Khi đã sửa dữ liệu, tạo lần tinh chỉnh mới từ best.pt. Kết quả được chọn theo validation. Chốt cấu hình trước khi đánh giá test.

Gói ZIP giữ một bản ảnh trong sources. Lệnh check tạo lại snapshot bất biến khi cần. Các chỉ số V5 được báo cáo cùng cỡ ảnh và cùng nhãn với V4. Box AP của khung bao mặt nạ và box AP từ nhánh detection được lưu riêng, xem benchmark.json. Mẫu TIF là kiểm tra phát triển cùng địa điểm, chưa chứng minh chất lượng ở địa điểm mới.

## Quy ước tọa độ cho Người 2

detections.csv ghi khung toàn raster, gốc pixel ở góc trên trái, x sang phải và y hướng xuống. Các giá trị ở biên điểm ảnh, đã cộng offset. Không cộng x_offset và y_offset thêm lần nữa. tile_name là ô có đóng góp chính, tiles ghi các ô liên quan.

boxes.geojson là đa giác bốn góc của khung pixel sau ghép. detections.geojson là mặt nạ, có thể nhiều phần hoặc có lỗ. Cả hai dùng WGS84 theo thứ tự kinh độ, vĩ độ. object_id và class_id khớp CSV. Dùng một trong hai lớp để tránh nhân đôi đối tượng khi hiển thị.

Người xem có thể mở kiem_tra.html với base.jpg cùng thư mục. HTML đã được kiểm tra cú pháp và liên kết tệp, chưa kiểm tra tương tác bằng trình duyệt. Có sẵn boxes.jpg và preview.jpg để đối chiếu.

Đường/cỏ gộp theo vùng liên thông, confidence là điểm cao nhất trong vùng. Còn khả năng nối nhầm, tách đôi vật thể tại biên hoặc gán nhầm lớp. Các chỉ số trong báo cáo dựa trên bộ mẫu nhỏ và nhãn phác. Kiểm tra GPS camera và sai số đổi ngược xác nhận tính nhất quán tọa độ, chưa thay thế điểm khống chế thực địa.

[Nguồn, giấy phép và cách đổi nhãn](DATA_SOURCES.md) được giữ cùng gói bàn giao.
