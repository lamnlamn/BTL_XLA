# V5, cải thiện nhà, đường và cỏ

Bộ dữ liệu 02a100eff77e, imgsz 512. Checkpoint `V5_stage3_standard`, SHA-256 `abe084b7ebab83ddb2e860dcad1eac337840d72768443979b8537077cdd7b68e`.

Trên 7 ô TIF cố định, Mask AP50 nhà 0,916, đường 0,667, cỏ 0,356. Chưa đạt đầy đủ mốc trên tập này. Mốc không được hạ để chốt bản bàn giao.

| Tập | V4 box mAP50 | V5 box | V4 mask mAP50 | V5 mask | Đạt đầy đủ mốc |
|---|---:|---:|---:|---:|---|
| Validation cố định, 11 ô | 0,581 | 0,606 | 0,609 | 0,614 | Chưa đạt |
| Test hỗn hợp, 16 ô | 0,641 | 0,660 | 0,662 | 0,681 | Chưa đạt |
| Test FloodNet nội bộ, 9 ô | 0,684 | 0,664 | 0,709 | 0,696 | Chưa đạt |
| Test TIF cũ, 7 ô | 0,561 | 0,737 | 0,555 | 0,695 | Chưa đạt |
| TIF bổ sung, 11 ô | 0,808 | 0,740 | 0,818 | 0,711 | Chưa đạt |

Mốc gồm mAP50 khung và mặt nạ từ 0,60, AP50 mỗi lớp từ 0,50. Đây là mục tiêu thực hành đã trao đổi, chưa có thang nghiệm thu do giảng viên cung cấp.

| Lớp trên 7 ô TIF cố định | V4 box AP50 | V5 box | V4 mask AP50 | V5 mask |
|---|---:|---:|---:|---:|
| Nhà | 0,484 | 0,776 | 0,484 | 0,916 |
| Xe | 0,947 | 1,000 | 0,947 | 1,000 |
| Tán cây | 0,605 | 0,539 | 0,621 | 0,539 |
| Đường | 0,450 | 1,000 | 0,450 | 0,667 |
| Cỏ | 0,317 | 0,371 | 0,272 | 0,356 |

Các lớp còn dưới mốc AP50 0,50, ghi theo chỉ số gốc trước làm tròn.

- Validation cố định, 11 ô, grass box 0.458093, grass mask 0.489974
- Test hỗn hợp, 16 ô, road box 0.457009, road mask 0.499184, grass box 0.323224, grass mask 0.362041
- Test FloodNet nội bộ, 9 ô, road box 0.403300, road mask 0.474422, grass box 0.358729, grass mask 0.420165
- Test TIF cũ, 7 ô, grass box 0.370747, grass mask 0.355733
- TIF bổ sung, 11 ô, tree_crown box 0.340332, tree_crown mask 0.344947, grass mask 0.496997

| Tập | V4 box detection gốc | V5 box detection gốc |
|---|---:|---:|
| Validation cố định, 11 ô | 0,581 | 0,604 |
| Test hỗn hợp, 16 ô | 0,645 | 0,675 |
| Test FloodNet nội bộ, 9 ô | 0,689 | 0,685 |
| Test TIF cũ, 7 ô | 0,561 | 0,737 |
| TIF bổ sung, 11 ô | 0,788 | 0,718 |

| IoU pixel trên 18 ô TIF | V4 | V5 | Confidence V5 |
|---|---:|---:|---:|
| Nhà | 0,572 | 0,573 | 0,050 |
| Xe | 0,659 | 0,828 | 0,375 |
| Tán cây | 0,221 | 0,284 | 0,125 |
| Đường | 0,519 | 0,311 | 0,700 |
| Cỏ | 0,463 | 0,404 | 0,575 |

V5 chưa tốt hơn V4 trên mọi tiêu chí. IoU pixel đường và cỏ của bản xuất toàn TIF còn giảm, dù AP trên 7 ô TIF tăng. V4 dùng confidence 0,25, V5 dùng ngưỡng riêng chọn trên validation. Giữ baseline_v4.pt để đối chứng hoặc chạy lại. Không xem gói bàn giao kỹ thuật là xác nhận đã đạt đầy đủ ngưỡng chất lượng.

Đã xóa 763.5 MiB theo danh sách cleanup_done.json. Dữ liệu gốc, TIF, môi trường Python, phần việc chung và các checkpoint đối chứng được giữ.

Box AP trong bảng đo khung bao lấy từ mặt nạ như CSV bàn giao. Chỉ số box của nhánh detection gốc được giữ riêng trong benchmark.json, trường native_results. Mask AP và nhãn giữ nguyên.

Test giữ nguyên ảnh và nhãn. Trọng số và imgsz được chọn bằng validation. TIF là đánh giá phát triển cùng địa điểm, các ô TIF học/val bổ sung không giao với ô kiểm thử và có khoảng cách ít nhất 160 pixel. Kết quả không chứng minh hiệu năng ở địa điểm mới.

Nhãn vẫn gồm nhãn phác và nhãn quy đổi từ semantic. Đa giác mới giữ lỗ, nhưng các tán nối nhau có thể vẫn gộp. Các con số mAP là chỉ số thực nghiệm, không phải phần trăm vật thể nhận đúng.
