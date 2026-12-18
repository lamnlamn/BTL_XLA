# Bài tập lớn Xử lý ảnh UAV

Phần Người 3 dùng YOLO26n-seg để nhận diện nhà, xe, tán cây, đường giao thông và thảm cỏ. V5 tiếp tục từ V4, có thêm dữ liệu tập trung nhà, đường và cỏ.

Repo BTL_XLA lưu phần AI của Người 3, các nguồn ảnh có nhãn, snapshot dữ liệu, trọng số và lịch sử thử nghiệm, kết quả tọa độ, báo cáo cùng gói bàn giao. Hai GeoTIFF đầu vào và bộ tham khảo Boruszyn cũng được lưu để chạy lại. WebODM, 87 ảnh UAV gốc của phần xử lý ảnh chung và môi trường Python cục bộ được giữ ngoài Git.

- [Bắt đầu bàn giao V5](UAV_Project/AI_YOLO/delivery/nguoi3_v5_20261217/BAT_DAU.md)
- [Kết quả so sánh V4/V5 và giới hạn](UAV_Project/AI_YOLO/reports/improvement_v5/summary.md)
- [Cách thêm dữ liệu và train tiếp](UAV_Project/AI_YOLO/HUONG_DAN_NANG_CAP.md)
- [Quy ước nhãn, cách chạy và tọa độ đầu ra](UAV_Project/AI_YOLO/SEGMENTATION.md)
- [Nguồn, giấy phép và biến đổi dữ liệu](UAV_Project/AI_YOLO/DATA_SOURCES.md)

Mức mAP50 và AP50 được báo cáo theo từng tập. Không diễn giải thành phần trăm số vật thể nhận đúng. TIF là đánh giá phát triển cùng địa điểm, chưa chứng minh độ chính xác ở địa điểm mới.

V5 chưa đạt đầy đủ ngưỡng chất lượng. Trên 7 ô TIF cố định, Mask AP50 nhà 0,916, đường 0,667 và cỏ 0,356. IoU vùng đường/cỏ trên 18 ô TIF còn giảm so với V4. Trọng số V4 được giữ để đối chứng.

## Lấy đầy đủ tệp từ GitHub

Model, GeoTIFF và ZIP sử dụng Git LFS. Cài Git cùng Git LFS, rồi chạy các lệnh sau với tài khoản có quyền truy cập repo.

~~~powershell
git lfs install
git clone https://github.com/lamnlamn/BTL_XLA.git
cd BTL_XLA
git lfs pull
~~~

Giữ nguyên cấu trúc thư mục sau khi clone. Nguồn nhãn và ảnh được giữ nguyên byte để tái lập mã phiên bản dataset. Đường dẫn máy cũ trong nhật ký là thông tin của lần chạy, các lệnh run.ps1 xác định gốc từ vị trí script. Repo không chứa .venv, cần dùng môi trường Python 3.13 có các thư viện trong requirements.txt và environment.json của gói bàn giao. Môi trường đã chạy được ghi đầy đủ, chưa kiểm tra cài mới trên máy khác.

## Cấu trúc chính

~~~text
UAV_Project/
  raw_images/                 87 ảnh UAV gốc, dùng chung
  outputs/                    GeoTIFF và dữ liệu chung của nhóm
  WebODM/                     Phần xử lý ảnh của thành viên khác
  reference/                  Bộ ảnh gốc Boruszyn và thông báo nguồn
  AI_YOLO/
    dataset/segment/sources/  Nguồn ảnh và nhãn YOLO polygon
    dataset/segment/versions/ Snapshot bất biến để tái lập các run
    dataset/audit_tif/        11 ô TIF kiểm tra phát triển
    weights/                  best.pt và best.json của bản bàn giao
    scripts/segment/          Nhập dữ liệu, train, xuất và kiểm tra kết quả
    runs/segment/             Checkpoint, cấu hình và nhật ký từng run
    outputs/segment/          CSV, GeoJSON, ảnh và HTML mỗi lần suy luận
    reports/improvement_v5/   So sánh mô hình, lựa chọn và nhật ký dọn tệp
    delivery/                 Gói bàn giao hiện hành
~~~

Phần Người 3 bàn giao model, dữ liệu có nhãn, đánh giá và kết quả tọa độ. WebODM, máy chủ bản đồ, phân tích phổ, tính diện tích và giao diện tổng hợp do các thành viên phụ trách tiếp nhận.

## Chạy trên máy hiện tại

Mở PowerShell tại thư mục dự án.

~~~powershell
.\UAV_Project\AI_YOLO\run.ps1 -Action check
.\UAV_Project\AI_YOLO\run.ps1 -Action test
.\UAV_Project\AI_YOLO\run.ps1 -Action infer -Source ".\UAV_Project\outputs\orthomosaic_cog.tif"
~~~

run.ps1 dùng môi trường Python riêng của AI_YOLO và trọng số đã chọn. Thêm -PythonPath để dùng môi trường khác. Gói ZIP không kèm môi trường Python hoặc TIF gốc, chỉ lưu một bản ảnh có nhãn và tạo snapshot khi chạy check.

## Lịch sử thử nghiệm

[Rà soát V1](UAV_Project/AI_YOLO/reports/ra_soat_v1.md), [kết quả V2 trên Boruszyn](UAV_Project/AI_YOLO/reports/ket_qua_boruszyn.md) và [so sánh V2–V4](UAV_Project/AI_YOLO/reports/ket_qua_floodnet.md) được giữ để đối chứng. Các chỉ số này mô tả những bản cũ. Mã nguồn V1 Detection, checkpoint và dữ liệu đã gán được giữ cho việc truy xuất, không dùng làm mặc định suy luận V5.
