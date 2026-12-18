# Nâng cấp dữ liệu và mô hình Người 3

Bản chốt hiện tại dùng V5, trọng số weights/best.pt và cấu hình best.json. Xem [so sánh V4/V5](../evaluation/summary.md) và [gói bàn giao](../BAT_DAU.md). Các checkpoint trước được giữ để đối chứng. Trạng thái đạt mốc được ghi theo từng tập, chưa thể khẳng định chất lượng ở địa điểm mới.

## Trên máy hiện tại

Mở PowerShell trong UAV_Project/AI_YOLO.

~~~powershell
.\run.ps1 -Action check
.\run.ps1 -Action infer -Source "..\outputs\orthomosaic_cog.tif"
~~~

Nguồn phải là GeoTIFF RGB/RGBA uint8 có CRS. Mỗi lần suy luận tạo thư mục outputs/segment mới, gồm CSV toàn ảnh, hai GeoJSON, ảnh xem trước và trang HTML ngoại tuyến. Lệnh không tự sửa các bản xuất cũ.

## Khi có dữ liệu mới

1. Đặt tên nguồn riêng cho mỗi đợt, chẳng hạn campus_02. Thu thập ảnh nhìn từ trên cao tương tự ảnh TIF đích và kiểm tra điều khoản sử dụng.
2. Chia địa điểm/chuyến bay vào train, val hoặc test trước khi cắt ảnh. Các ô chồng lấn và cùng vật thể phải ở cùng tập. Giữ nguyên bộ test để so sánh các lần chạy.
3. Gán polygon đầy đủ năm lớp. Chỉ dùng TXT rỗng cho ảnh đã kiểm tra và thực sự không có đối tượng thuộc năm lớp. Bộ chỉ có nhãn xe nhưng còn nhà, đường, cây hoặc cỏ chưa gán cần được hoàn thiện trước khi ghép.
4. Xuất ZIP YOLO Segmentation có data.yaml, hoặc CVAT for images XML có polygon. Xem [định dạng chi tiết](SEGMENTATION.md). Bộ semantic PNG như FloodNet cần chuyển đổi và rà lại trước khi nhập.

~~~powershell
.\run.ps1 -Action import -DatasetName campus_02 -Source "D:\data\campus_02.zip"
.\run.ps1 -Action check
~~~

Xem trang reports/review_<ma>.html vừa tạo. Nếu nhãn đúng, tinh chỉnh trên toàn bộ nguồn hiện có.

~~~powershell
.\run.ps1 -Action train -Epochs 20
~~~

Mặc định lấy mẫu tif_lawn và tif_roads bốn lần mỗi epoch nếu có, các nguồn khác một lần. Điều chỉnh khi dữ liệu mới làm thay đổi phân bố. Các ảnh lặp chỉ tăng số lần lấy mẫu, không tạo thêm địa điểm độc lập.

~~~powershell
.\run.ps1 -Action train -Epochs 30 -RepeatSource @("tif_lawn=4","tif_roads=4","campus_02=2")
~~~

Mỗi lần chạy tạo run mới. Dùng kết quả validation và lỗi trực quan để quyết định có thay trọng số bàn giao hay không. Trọng số mới không tự ghi đè weights/best.pt. Báo cáo AP từng lớp và đánh giá test sau khi chọn mô hình. Mục tiêu đã trao đổi là mAP50 khung/mặt nạ từ 0,60 và AP50 từng lớp từ 0,50. Đây là mục tiêu thực hành, chưa phải điều kiện do giảng viên cung cấp.

Khi thử một checkpoint mới, truyền -Weights để giữ bản bàn giao hiện tại. Nếu checkpoint chưa có JSON hiệu chỉnh tương ứng, inference dùng confidence 0,25. Chỉ thay best.pt cùng best.json sau khi đã đo validation, hiệu chỉnh ngưỡng và kiểm tra bản xuất mới. Không tái sử dụng ngưỡng confidence của model cũ với trọng số mới.

~~~powershell
.\run.ps1 -Action infer -Weights ".\runs\segment\<ten_run>\weights\best.pt" -Source "D:\data\site.tif"
~~~

## Nếu bị ngắt khi train

~~~powershell
.\run.ps1 -Action resume -Weights ".\runs\segment\<ten_run>\weights\last.pt"
~~~

Dùng last.pt chưa hoàn tất có trạng thái optimizer và đúng phiên bản dữ liệu. Nếu đã thêm hoặc sửa dữ liệu, tạo lần tinh chỉnh mới từ best.pt thay cho tiếp tục trạng thái cũ. Các snapshot trong dataset/segment/versions được giữ nguyên để tái lập.

## Kiểm tra bàn giao sau nâng cấp

- Đo cùng tập kiểm định với bản trước, ghi AP50, AP50–95, Precision và Recall cho mỗi lớp.
- Xem cả các ảnh có đối tượng và ảnh nền để phát hiện nhận nhầm.
- Chạy inference trên TIF, kiểm tra khung toàn ảnh và các trường ô ảnh/offset.
- Đối chiếu detections.csv, boxes.geojson, detections.geojson và mã băm nguồn.
- Ghi rõ lớp còn yếu và điều kiện ảnh thử nghiệm trước khi gửi nhóm.

Bổ sung ảnh không tự bảo đảm điểm cao hơn. Chất lượng nhãn, cách chia địa điểm, độ phân giải vật thể và phân bố lớp cần được giữ nhất quán.
