# Rà soát YOLO V1 và phương án nhận diện 5 lớp

**V1 chạy được nhưng chưa đáp ứng mục tiêu.** Trọng số hiện tại chỉ biết nhà, xe và tán cây. Trong 138 ảnh cắt, 20 ảnh có nhãn. Bốn ảnh kiểm định chỉ chứa nhãn tán cây. Việc tăng số vòng huấn luyện sẽ không bổ sung thông tin về đường và thảm cỏ.

[Xem toàn cảnh](../outputs/previews/orthomosaic_cog_preview.png) · [Tra từng ảnh](tiles_v1.csv) · [Cấu trúc và lệnh kiểm tra](../../../README.md)

## 1. Cần chọn loại đầu ra trước khi gán nhãn

| Phương án | Kết quả và lợi ích | Phần việc cần làm |
|---|---|---|
| **A. Một YOLO26 phân đoạn ngữ nghĩa** | Bản đồ mỗi pixel thuộc một lớp. Phù hợp nếu mục tiêu chính là tô đúng 5 loại trên TIF và tính diện tích. | Vẽ vùng cho cả 5 lớp, quy định nền và vùng bỏ qua. Các xe hoặc tán cây chạm nhau có thể dính thành một vùng, khó đếm riêng. |
| **B. YOLO phát hiện 3 lớp và phân đoạn đường, cỏ riêng** | Mỗi nhà, xe và tán cây có khung và độ tin cậy. Đường và cỏ có ranh giới vùng. Tận dụng được 92 khung hiện tại sau khi rà soát. | Cần hai đầu ra cùng hệ tọa độ. Thống nhất với người phụ trách phân loại vùng về phần đường và cỏ, tránh gán nhãn hai lần. |
| **C. Một YOLO phân đoạn từng đối tượng** | Có đường bao và mã riêng cho từng xe, nhà, cây. Có thể biểu diễn từng mảng đường, cỏ bằng đa giác. | Vẽ lại đường bao, quy định cách tách mảng đường và cỏ, rồi ghép các phần bị cắt ở biên. |

**Đề xuất A** nếu cần một mô hình duy nhất cho bản đồ năm lớp. Chọn B nếu nhóm cần đếm từng xe, nhà hoặc tán cây và muốn tận dụng phần đã gán nhãn. C phù hợp khi vừa cần một mô hình vừa cần tách từng vật thể. Đóng khung một đoạn đường cong dễ lấy cả cỏ và sân vào khung.

Môi trường Ultralytics trong dự án có cấu hình `yolo26-sem.yaml` và `yolo26-seg.yaml`. Hai cấu hình này mô tả kiến trúc. Thư mục dự án hiện chỉ có trọng số phát hiện đối tượng. Chưa có mô hình phân đoạn đã huấn luyện cho ảnh mẫu.

### Những quy ước còn thiếu

- **Nhà và cây.** Chọn phần mái nhìn thấy hay toàn bộ công trình. Chọn vùng tán lá liền nhau hay tách từng cây. Thống nhất cách xử lý cây che mái, bóng đổ và vật thể bị cắt ở mép.
- **Xe và đường.** Chốt phạm vi phương tiện, đường đất, lối đi bộ, lối vào nhà và bãi đỗ. Với bản đồ một lớp trên mỗi pixel, đề xuất ưu tiên phần vật thể nhìn thấy, chẳng hạn xe che mặt đường.
- **Thảm cỏ.** Làm rõ có tính ruộng, cỏ khô và bụi rậm hay chỉ tính bãi cỏ. Dành lớp nền cho bề mặt khác. Bỏ qua pixel trong suốt và vùng chưa xác định khi huấn luyện, đánh giá và tính diện tích.

## 2. Dữ liệu thực tế

Đã đối chiếu [XML trong ZIP CVAT](../dataset/cvat/pilot_01/annotations.zip), 20 ảnh gốc của đợt gán nhãn, 20 tệp TXT và các bản sao train/val. Tên, kích thước, ID và 92 khung khớp sau khi quy đổi khung xoay về khung thẳng. Tọa độ chuẩn hóa nằm trong khoảng 0–1. Sai số làm tròn không quá 0,000001. XML chỉ có hình chữ nhật, chưa có mặt nạ phân đoạn.

| Lớp V1 | Số ảnh có nhãn lớp này | Khung train | Khung val | Tổng khung |
|---|---:|---:|---:|---:|
| 0 · building · nhà | 7 | 8 | 0 | 8 |
| 1 · vehicle · xe | 12 | 27 | 0 | 27 |
| 2 · tree_crown · tán cây | 19 | 47 | 10 | 57 |
| **Tổng** | **20 ảnh phân biệt** | **82** | **10** | **92** |

Chưa có nhãn đường hoặc thảm cỏ. 118 ảnh còn lại chưa được gán nhãn. Không dùng mặc định những ảnh đó làm ảnh nền. Trong 20 ảnh đã gán nhãn, cả 20 đều có ít nhất một đối tượng.

### Những trường hợp cần xem lại

- 44/92 khung chạm mép ảnh, gồm 6/8 khung nhà. [Một phần mái ở mép trái](../outputs/previews/yolo_validation/tile_x02560_y01536.png) chỉ rộng khoảng 24 pixel và cao 214 pixel. Cần chốt cách xử lý phần mái nhỏ trước khi gán tiếp.
- Cùng một xe trắng xuất hiện ở góc giao của [ảnh 1](../outputs/previews/yolo_validation/tile_x02048_y01024.png), [ảnh 2](../outputs/previews/yolo_validation/tile_x02560_y01024.png), [ảnh 3](../outputs/previews/yolo_validation/tile_x02048_y01536.png) và [ảnh 4](../outputs/previews/yolo_validation/tile_x02560_y01536.png). Vì vậy 27 khung xe có thể đại diện cho ít hơn 27 xe thực tế.
- [Các tán cây sát nhau](../outputs/previews/yolo_validation/tile_x02048_y04096.png) và [vùng có cây lẫn bụi rậm](../outputs/previews/yolo_validation/tile_x03072_y04096.png) cần được rà lại theo cùng một quy tắc. Tệp nhãn đúng định dạng chưa bảo đảm đã đánh dấu đủ đối tượng.

### Chia tập theo vị trí

Không phát hiện giao nhau về pixel giữa 16 ảnh train và 4 ảnh val hiện tại. Trong 5 nhóm ảnh nối nhau qua các vùng chồng lấn, một nhóm 15 ảnh chứa toàn bộ nhà và xe. Nếu giữ trọn từng nhóm và dùng đủ 20 ảnh, không cách chia nào đưa cả hai lớp này vào cả train lẫn val. Bộ “Ảnh test 1” trùng từng byte với 20 ảnh đã gán nhãn, nên chưa có tập kiểm thử độc lập.

**Phương án thử cho 3 lớp nếu chưa có ảnh mới**, chưa áp dụng. Chọn 4 ảnh cùng `x=2048`, với `y=3584, 4096, 4608, 5120` làm val. Tạm để riêng `tile_x02048_y03072.png` làm vùng đệm. 15 ảnh train còn lại có 5 khung nhà, 18 xe, 43 tán cây. Val có 3 khung nhà, 2 xe, 14 tán cây. Khoảng cách gần nhất giữa hai tập là 384 pixel. Bốn ảnh này đã được V1 học, nên phải huấn luyện lại từ trọng số ban đầu nếu dùng cách chia này. Đây chỉ là phép thử quy trình.

**Cho kết quả cuối kỳ**, ưu tiên thêm cảnh có nhà và xe ở vị trí độc lập. Khoanh vùng train, val và test trên ảnh gốc trước khi cắt, chừa vùng đệm và kiểm tra số mẫu từng lớp. Không dùng COG và RAW làm hai cảnh khác nhau. Hai tệp có cùng 5.598 × 7.239 pixel, cùng phép biến đổi tọa độ và toàn bộ giá trị RGBA ở độ phân giải gốc giống nhau.

### Ảnh chưa gán nhãn đáng xem trước

| Ảnh | Lý do chọn |
|---|---|
| [x02048 y00000](../dataset/detection/images/tile_x02048_y00000.png) | Mái nhà cắt mép, cây và cỏ. V1 không xuất khung. |
| [x02560 y05120](../dataset/detection/images/tile_x02560_y05120.png) | Mái nhà và bóng cây. Ảnh chồng lên hai ảnh train, nên cần giữ cùng vùng khi chia tập. |
| [x01024 y03072](../dataset/detection/images/tile_x01024_y03072.png) | Đường nhựa và lề cỏ. V1 xuất hai khung nhà. |
| [x04096 y00512](../dataset/detection/images/tile_x04096_y00512.png) | Mặt đường cong, lối đi màu sáng và cỏ. Dùng để thống nhất ranh giới lớp đường. |
| [x03072 y01024](../dataset/detection/images/tile_x03072_y01024.png) | Tán cây, thảm cỏ và đường đất. Phù hợp để chốt quy tắc gán nhãn đường đất. |

Trong [bảng kiểm kê](tiles_v1.csv), `gt_*` là số khung gán tay, ô trống là chưa có nhãn. `pred_*` là số dự đoán đã lưu, trước khi gộp trùng. `overlaps_train` và `overlaps_val` đếm các ảnh khác giao với ảnh đang xét. Trong 118 ảnh chưa gán nhãn, 69 ảnh không giao với tập nào và 13 ảnh giao với cả hai tập. Chưa giao nhau về pixel vẫn có thể cùng một cảnh.

## 3. Kết quả V1 và giới hạn đánh giá

- [Nhật ký huấn luyện](../runs/detect/uav_yolo26n_v1/results.csv) kết thúc ở epoch 25. Tại epoch 5, precision 0,3132, recall 0,1000, mAP50 0,05759 và mAP50–95 0,02037. Báo cáo bàn giao ghi precision 0,325 và mAP50–95 0,0222. Cần ghi rõ lần đánh giá tương ứng, tránh trộn số liệu giữa nhật ký từng epoch và lần đánh giá riêng của trọng số tốt nhất.
- Ở lần dự đoán đã lưu, 66/138 ảnh có 129 khung, gồm 88 nhà, 32 xe và 9 tán cây. Cả 4 ảnh val đều không có khung ở ngưỡng 0,15. Chỉ số mAP tính qua nhiều ngưỡng nên không tương đương việc đếm khung ở ngưỡng này. Các dự đoán trên 138 ảnh có cả ảnh train và ảnh chưa gán nhãn, không dùng để tính độ chính xác tổng quát.
- Đã nạp lại `best.pt` trên CPU. [Đoạn đường cong](../runs/detect/uav_prediction_v1/tile_x04096_y00512.jpg) vẫn bị gọi là nhà với độ tin cậy 0,5684. Trong [ảnh xe bán tải](../runs/detect/uav_prediction_v1/tile_x02560_y02560.jpg), cùng một xe nhận cả nhãn nhà 0,809 lẫn xe 0,618. Đối chiếu [nhãn CVAT](../outputs/previews/yolo_validation/tile_x02560_y02560.png) cho thấy đây là xe.
- Chưa có `evaluate.py` riêng hay lần chạy V2. Mã chia tập hiện yêu cầu 20 ảnh, chọn theo số ảnh và không kiểm tra đủ lớp. Mã huấn luyện đang cố định 16/4. Cần thay các ràng buộc này khi lập V2. So sánh mô hình phát hiện trên cùng vùng kiểm thử độc lập bằng AP từng lớp. Với phân đoạn ngữ nghĩa, dùng IoU từng lớp và mIoU, đồng thời kiểm tra đường bị đứt và vùng cỏ lẫn cây.

## 4. Tọa độ và bàn giao WebGIS

| Đã xác minh | Việc còn thiếu |
|---|---|
| [Metadata AI](../../outputs/tiles_metadata.csv) có 138 ảnh 640 × 640, bước 512 pixel. [Bộ xuất cho nhóm](../outputs/tiles_for_team/orthomosaic_cog/tile_coordinates.txt) có 165 ảnh, trong đó 35 ảnh biên nhỏ hơn 640 × 640. Hai bộ trùng 124 tên và nội dung. | Dùng đúng metadata theo bộ ảnh. Không ghép theo thứ tự dòng. Bộ AI bỏ sót 93.238 pixel có alpha lớn hơn 0, tương đương 0,267% vùng hợp lệ. Cần phủ phần biên nếu yêu cầu bản đồ đầy đủ. |
| 42,76% pixel hợp lệ nằm trong ít nhất hai ảnh AI. Tệp dự đoán đang lưu tọa độ chuẩn hóa theo từng ảnh. | Quy về pixel toàn cảnh theo chiều rộng, chiều cao và độ lệch của từng ảnh. Với khung, đổi cả bốn góc, lọc trùng và rà xung đột lớp. Với mặt nạ, ghép vùng chồng trước khi tính diện tích. |
| Hai TIF ghi EPSG:32617, khoảng 5 cm/pixel. Tâm ảnh quy về WGS84 nằm trong phạm vi GPS của 87 ảnh gốc. [Báo cáo xử lý](../../QualityReports.pdf) ghi tham chiếu GPS, sai số GPS tổng khoảng 1,09 m. | Chưa kiểm chứng độc lập bằng điểm khống chế tại khu vực mẫu. Không dùng GCP Boruszyn cho TIF này. Thống nhất với người làm backend về hệ tọa độ, thứ tự kinh độ và vĩ độ, mã đối tượng, lớp, độ tin cậy, hình học và phiên bản mô hình. |

Hiện có tọa độ **ô ảnh**. Chưa có bảng tọa độ **từng vật thể** đã gộp trùng, mặt nạ toàn cảnh hoặc GeoJSON kết quả AI. Cần thống nhất ai xuất GeoJSON và kiểm tra lớp kết quả trên nền TIF trước khi đưa lên Leaflet.

## 5. Trình tự sau khi chọn phương án

1. Chốt đầu ra A, B hoặc C và quy ước về đường, thảm cỏ, tán cây. Gán thử trên các ảnh có nhiều loại bề mặt để thống nhất cách hiểu.
2. Bổ sung khu vực có nhà và xe. Giữ riêng vùng kiểm thử trước khi tạo ảnh cắt. Lập bộ dữ liệu V2 độc lập và rà lại phân bố lớp, vùng chồng, mép ảnh và nền.
3. Chạy thử trên CPU, lưu cấu hình và chỉ số từng lớp. Kiểm tra lại các lỗi ở mục 3. Chỉ so sánh trực tiếp V1 và V2 khi cùng loại đầu ra, cùng nhãn và cùng vùng đánh giá chưa được học.
4. Ghép kết quả lên TIF, kiểm tra tọa độ ở biên và giữa ảnh, rồi bàn giao theo định dạng nhóm thống nhất.
