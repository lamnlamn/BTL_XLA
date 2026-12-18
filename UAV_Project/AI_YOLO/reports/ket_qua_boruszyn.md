# Kết quả thử nghiệm YOLO26n-seg trên Boruszyn

**Mô hình đã học cả năm lớp, nhưng chưa nhận diện đường đủ tin cậy trên ảnh TIF chính.** Đây là lần thử đầu của phương án B, phục vụ đánh giá dữ liệu và kiểm tra quy trình WebGIS.

[Trọng số đã chọn](../runs/segment/boruszyn_90e24031a670_20261215_210419/weights/best.pt) · [Ảnh kết quả TIF](../outputs/segment/orthomosaic_cog_20261215_211341/preview.jpg) · [Nhãn thử nghiệm](review_368b4742b0d7.html) · [Bổ sung dữ liệu](../SEGMENTATION.md)

## Dữ liệu và cách đánh giá

- Từ 46 ảnh Boruszyn, chọn 3 ảnh 4946, 4951 và 4964, cắt 26 ô rồi đưa về 512 × 512 px. Chỉ dùng Boruszyn cho huấn luyện và chọn trọng số. Nhiều xe và tòa nhà xuất hiện nhiều lần, số khung cao hơn số vật thể độc lập.
- 22 ô huấn luyện có 224 đa giác. 4 ô kiểm định cùng địa điểm thuộc vùng khác có 51 đa giác và chỉ một xe. Kiểm tra vùng chồng bằng cách căn ảnh 4946 và 4964 về 4951 qua SIFT và RANSAC trên bản thu nhỏ cho kết quả không giao với ô val. Đây là ước lượng ảnh phẳng, không chứng minh độc lập tuyệt đối.
- 7 ô TIF chính không giao nhau, 36 đa giác được phác riêng để thử khả năng áp dụng sang khu vực khác. Các ô này có cả trường hợp từng xem khi rà V1. Bộ mẫu có chủ đích, chưa đại diện cho toàn cảnh, không dùng để chọn trọng số hoặc huấn luyện V2.
- Nhãn phác bằng cách quan sát ảnh. Một số tán cây được xấp xỉ bằng đa giác 12 đỉnh. Có thể còn thiếu vật thể nhỏ, sai đường viền, bóng đổ hoặc nhầm bề mặt. Cần người gán nhãn kiểm tra lại cả train, val và test trước khi sử dụng kết quả trong báo cáo cuối kỳ.
- [Phiên bản huấn luyện](../dataset/segment/versions/90e24031a670/manifest.csv) và [phiên bản thêm test](../dataset/segment/versions/368b4742b0d7/manifest.csv) có cùng train/val. YOLO26n-seg khởi tạo từ trọng số Ultralytics, 50 epoch trên CPU, batch 4, AdamW, seed 42, khoảng 6 phút 32 giây cho phần huấn luyện. Xem [cấu hình](../runs/segment/boruszyn_90e24031a670_20261215_210419/args.yaml) và [nhật ký](../runs/segment/boruszyn_90e24031a670_20261215_210419/results.csv).

## Đánh giá lại best.pt

| Tập | Đầu ra | Precision | Recall | mAP50 | mAP50–95 |
|---|---|---:|---:|---:|---:|
| Boruszyn val | Khung | 0,463 | 0,415 | 0,404 | 0,225 |
| Boruszyn val | Mặt nạ | 0,456 | 0,407 | 0,387 | 0,178 |
| TIF mẫu | Khung | 0,492 | 0,572 | 0,485 | 0,207 |
| TIF mẫu | Mặt nạ | 0,669 | 0,459 | 0,410 | 0,173 |

| Lớp | Nhãn train | Nhãn val | Nhãn TIF | AP50 mặt nạ val | AP50 mặt nạ TIF |
|---|---:|---:|---:|---:|---:|
| Nhà | 35 | 25 | 3 | 0,678 | 0,250 |
| Xe | 23 | 1 | 10 | 0,143 | 0,412 |
| Tán cây | 132 | 14 | 16 | 0,635 | 0,447 |
| Đường | 7 | 4 | 2 | 0,025 | 0,097 |
| Cỏ | 27 | 7 | 5 | 0,452 | 0,845 |

[Nguồn chỉ số val](../runs/segment/boruszyn_90e24031a670_20261215_210419/val_best/metrics.json) · [Nguồn chỉ số TIF](../outputs/segment/orthomosaic_cog_20261215_211138/test_best/metrics.json)

AP50 đo theo nhiều ngưỡng tin cậy. Giá trị này không phải tỉ lệ phần trăm số vật thể được nhận đúng. Kết quả không so sánh trực tiếp với V1 vì loại nhãn, lớp và tập đánh giá đã thay đổi.

## Bản xuất toàn cảnh để thử trên WebGIS

Ở ngưỡng 0,25, mô hình sinh 284 dự đoán trên các ô. Sau khi lọc mảnh nhỏ hơn 64 pixel vuông, gộp vùng bề mặt và hạn chế trùng lặp, còn 201 hình học gồm 43 nhà, 10 xe, 100 tán cây, 48 vùng cỏ và 0 vùng đường. Đây là số dự đoán. Mặt đường, sân và vùng biên ảnh còn bị gán thành nhà. Có xe bị bỏ sót và nhiều tán cây chưa được tách đúng.

- Dùng [CSV](../outputs/segment/orthomosaic_cog_20261215_211341/detections.csv), [GeoJSON](../outputs/segment/orthomosaic_cog_20261215_211341/detections.geojson) và [metadata](../outputs/segment/orthomosaic_cog_20261215_211341/metadata.json) trong cùng thư mục. Trên ảnh xem trước, nhà màu hồng, xe xanh dương, tán cây xanh đậm và cỏ xanh nhạt.
- [36 vùng nghi là đường](../outputs/segment/orthomosaic_cog_20261215_211341/review_only_road/preview.jpg) có điểm từ 0,05 đến dưới 0,25, gồm cả dự đoán sai ở sân và ruộng. Chỉ dùng để chọn vùng cần xem xét. Không ghép vào lớp đường chính thức hoặc dùng làm nhãn tự động.
- Đã kiểm tra 201 hình học và 36 vùng xem xét, ID khớp CSV, vòng đa giác khép kín và hộp bao sau khi đổi ngược từ WGS84 khớp tọa độ ảnh trong sai số dưới 0,0001 pixel. Phép thử kiểm tra tính nhất quán chuyển tọa độ, chưa xác thực độ chính xác định vị tại thực địa.

## Ưu tiên lần tiếp theo

1. Duyệt nhãn đường và cỏ, bổ sung nhiều đoạn đường liên tục, giao lộ, đường cong, lề cỏ, sân bê tông và bãi đỗ. Tách hẳn 7 ô kiểm thử cùng vùng chồng lấn khỏi dữ liệu học.
2. Bổ sung nhà và xe từ khu vực khác, nhất là mái sáng và xe nhỏ. Rà riêng khung nhà bị cắt ở biên, tán cây chồng nhau và nhãn còn thiếu. Mở rộng val với nhiều xe, đường, cỏ ở địa điểm mới.
3. Giữ một tập kiểm tra cuối kỳ chưa dùng để chọn cấu hình. Đo lại cả mô hình cũ và mới trên cùng tập, báo cáo AP từng lớp và đối chiếu trực quan trước khi thay trọng số.

Nguồn Boruszyn do Andrew Zaborowski chụp, ghi công OpenStreetMap-PL, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). [Ghi chú bộ gốc](../../reference/odm_boruszyn_kap-master/README.md).
