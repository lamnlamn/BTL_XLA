# Kết quả bổ sung FloodNet và bàn giao Người 3

Đây là báo cáo lịch sử V2–V4. Bản hiện hành nằm ở [so sánh V4/V5](improvement_v5/summary.md). Ở lần chốt V4, đã chọn **V4** bằng cùng tập kiểm định 12 ô. Điểm fitness V3 0,660, V4 0,700.

[Gói bàn giao hiện hành](../delivery/nguoi3_v5_20261217/BAT_DAU.md) và [báo cáo Word V4 lưu trữ](history/v4/BAO_CAO_NGUOI_3.docx).

## Dữ liệu
104 ảnh và 347 mặt nạ FloodNet đã tải. Chọn 61 ảnh, tạo 67 ô train, 7 ô val, 9 ô test nội bộ. Thêm 22/4 ô Boruszyn và 6/1 ô nền của TIF. Bản hiện tại có 95 ảnh train, 12 val và 16 test. 11 ô TIF bổ sung nằm riêng để đánh giá phát triển.

Nguồn FloodNet có nhãn semantic. Các đối tượng được xấp xỉ từ vùng liên thông, có chỉnh quy ước đường. Nhãn phác cần rà lại. Xem [nguồn, giấy phép và biến đổi](../DATA_SOURCES.md).

## So sánh cùng tập, imgsz 512

| Tập | V2 mask mAP50 | V3 | V4 |
|---|---:|---:|---:|
| Kiểm định cố định, 11 ô | 0,271 | 0,556 | 0,609 |
| Kiểm thử hỗn hợp, 16 ô | 0,322 | 0,663 | 0,662 |
| FloodNet nội bộ, 9 ô | 0,324 | 0,713 | 0,709 |
| TIF cũ, 7 ô | 0,410 | 0,545 | 0,555 |
| TIF bổ sung, 11 ô | 0,508 | 0,787 | 0,818 |

| Lớp TIF 7 ô | Nhãn | V2 mask AP50 | Bản chọn |
|---|---:|---:|---:|
| Nhà | 3 | 0,250 | 0,484 |
| Xe | 10 | 0,412 | 0,947 |
| Tán cây | 16 | 0,447 | 0,621 |
| Đường | 2 | 0,097 | 0,450 |
| Cỏ | 5 | 0,845 | 0,272 |

Bản xuất toàn TIF có 214 vùng. CSV và hai GeoJSON đã khớp ID, hình học và phép đổi tọa độ.

| Lớp | Số dự đoán | IoU pixel trên 18 ô |
|---|---:|---:|
| Nhà | 21 | 0,572 |
| Xe | 18 | 0,659 |
| Tán cây | 59 | 0,221 |
| Đường | 37 | 0,519 |
| Cỏ | 79 | 0,463 |

Không diễn giải AP là phần trăm số vật thể đúng. Không cộng offset thêm vào khung CSV. Điểm GPS nằm trong vùng mặt nạ theo thứ tự kinh độ, vĩ độ.

## Phạm vi kết luận
Đã hoàn thiện vật phẩm kỹ thuật để nhóm tích hợp. Độ chính xác vẫn có giới hạn theo từng lớp. TIF đã được xem khi phát triển và có thêm các ô nền của cùng địa điểm trong tập học V4. Các ô kiểm thử không giao với ô học, nhưng kết quả TIF không phải thử nghiệm mù trên địa điểm độc lập.

Chưa có nhãn được người thứ hai xác nhận. Ranh giới cỏ và cây bụi có thể nhầm. Nhãn cây liên thông có thể gộp nhiều tán, không dùng số vùng để khẳng định số cây thật. Độ chính xác thực địa cần điểm khống chế độc lập.

Mục tiêu tham khảo mAP50 0,60 và từng lớp 0,50 cần đối chiếu từng bảng. Không gọi mọi lớp đều đạt chỉ dựa vào điểm trung bình.

[Lựa chọn trọng số](evaluation_4d1c202112cd/selection.json) · [Đánh giá V2](evaluation_4d1c202112cd/V2/summary.json) · [V3](evaluation_4d1c202112cd/V3/summary.json) · [V4](evaluation_4d1c202112cd/V4/summary.json)
