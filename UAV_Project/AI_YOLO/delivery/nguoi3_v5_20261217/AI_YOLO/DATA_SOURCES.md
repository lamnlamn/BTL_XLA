# Nguồn dữ liệu và thay đổi

## FloodNet

Nguồn công bố của BinaLab là [FloodNet Supervised v1.0](https://github.com/BinaLab/FloodNet-Supervised_v1.0). Tải ảnh từ [bản lưu TorchGeo](https://huggingface.co/datasets/torchgeo/floodnet) ở commit c5ea256ffb7832d5ae78cda3f4b812521faf32c5. Danh sách tệp, CRC và SHA-256 nằm trong dataset/external/floodnet/provenance.json. Trình tải kiểm tra CRC đối với chỉ mục ZIP từ cùng commit.

Giấy phép dữ liệu là [Community Data License Agreement, Permissive 1.0](https://cdla.dev/permissive-1-0/), theo thông báo của nhóm tác giả. Giữ thông báo nguồn và liên kết giấy phép khi chia sẻ dữ liệu đã xử lý. Bản đã xử lý trong dự án đã được cắt, thu nhỏ và đổi nhãn, không đại diện cho bản gốc chưa chỉnh sửa.

Rahnemoonfar, Maryam, Tashnim Chowdhury, Argho Sarkar, Debvrat Varshney, Masoud Yari, and Robin Roberson Murphy. “FloodNet. A High Resolution Aerial Imagery Dataset for Post Flood Scene Understanding.” IEEE Access 9 (2021), 89644–89654. DOI [10.1109/ACCESS.2021.3090981](https://doi.org/10.1109/ACCESS.2021.3090981).

- Đã tải 104 ảnh và 347 mặt nạ trong nhóm Train/Labeled/Non-Flooded của bản lưu. Chỉ 61 ảnh được đưa vào phiên bản chốt, gồm 45 ảnh train, 7 ảnh val và 9 ảnh test nội bộ. Đã dọn 43 JPG không dùng ở bất kỳ tập nào, vẫn giữ mặt nạ và chỉ mục tải để truy xuất lại nguồn.
- Các tên train, val, test trong dự án là cách chia nội bộ. Chúng đều bắt nguồn từ phần train có nhãn của bộ thử thách trong bản lưu, không phải kết quả trên bộ test chính thức FloodNet.
- Quy đổi ID 2 thành building, 7 thành vehicle, 6 thành tree_crown, 4 thành road và 9 thành grass. Nước, hồ bơi và các lớp khác thành nền.
- Một số nhãn đường của nguồn bao gồm sân, bãi đỗ và lối đi. Các quy tắc chỉnh sửa đã ghi trong scripts/segment/prepare_floodnet.py. Có thể còn khác biệt về cách hiểu đường nội bộ.
- Nhãn gốc phân lớp từng pixel. Đa giác trong dự án được lấy từ các thành phần liên thông, lọc mảnh nhỏ và đơn giản hóa. Chúng là nhãn đối tượng xấp xỉ. Cụm cây liền nhau có thể thành một đối tượng. Lỗ trong vùng ở nhãn cũ có thể bị lấp.
- Các ô từ cùng ảnh được giữ trong một tập. Khoảng cách GPS camera gần nhất giữa train/val khoảng 680 m, train/test khoảng 1.048 m và val/test khoảng 1.931 m. Vẫn có ảnh cùng cảnh trong mỗi tập. Khoảng cách camera không chứng minh mọi ranh giới ảnh hoàn toàn không giao nhau.

V5 thêm nguồn floodnet_focus gồm 91 ô train, cắt từ chính 45 ảnh train trên. Ưu tiên các mái nhà lớn hơn trong ô và thêm ví dụ đường, cỏ. Không thêm ảnh từ val/test vào train. Đây là vùng cắt bổ sung, không phải 91 ảnh chụp độc lập. Vùng cắt và ảnh gốc được ghi ở windows.csv. Công cụ prepare_focus_v5.py giữ lỗ đa giác bằng một khe dưới pixel, giảm việc nhãn cỏ phủ lên mái hoặc sân. Nhãn các tập kiểm thử được giữ nguyên. Độ khớp với mặt nạ semantic của nhãn mới được đo trong label_fidelity.json, chưa thay thế kiểm tra thủ công từng ảnh.

## Boruszyn

Ảnh do Andrew Zaborowski chụp, ghi công OpenStreetMap-PL theo [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Ghi chú gốc được giữ trong ../reference/odm_boruszyn_kap-master/README.md. Bản dùng cho AI gồm 26 ô cắt từ 3 ảnh, nhãn được phác bằng quan sát. Tên nguồn, vùng cắt và tập chia trong dataset/segment/sources/boruszyn/windows.csv.

## TIF của nhóm

Ảnh đầu vào là ../outputs/orthomosaic_cog.tif. Có 7 ô có nhãn trong nguồn tif_sample và 11 ô đánh giá bổ sung trong dataset/audit_tif. Toàn bộ ảnh TIF này được giữ ngoài tập học và tập chọn trọng số của V2/V3. Các nhãn được phác để kiểm tra, có thể thiếu đối tượng hoặc sai đường biên và chưa được người thứ hai xác nhận. Kết quả phục vụ đánh giá thực nghiệm trên mẫu nhỏ.

Sau khi phân tích lỗi V3, đã thêm nguồn tif_background cho V4, gồm 6 ảnh train và 1 ảnh val đã được rà là nền theo quy ước hẹp của dự án. Chúng gồm đất canh tác, cây bụi hoang và lối đi riêng, cách mỗi ô kiểm thử đã có ít nhất 160 pixel. Cây bụi hoang được coi là nền theo yêu cầu của dự án. Lần tinh chỉnh này có dữ liệu cùng địa điểm với ảnh kiểm thử, nên kết quả TIF là đánh giá phát triển. Tập 18 ô kiểm thử không được đưa vào học hoặc chọn trọng số. Chi tiết vùng cắt trong dataset/segment/sources/tif_background/windows.csv.

V5 bổ sung tif_lawn với 3 ô train và 2 ô val, tif_roads với 1 ô train và 1 ô val. Nhãn được phác theo ảnh RGB, bóng đổ trên bãi cỏ vẫn thuộc cỏ, sân đất và lối riêng thuộc nền. Các ô mới cách 18 ô kiểm thử ít nhất 160 pixel. Các ô khác tập mới cũng được kiểm tra cách nhau tối thiểu 160 pixel. Quy tắc gán nhãn, tọa độ và kích thước nằm trong windows.csv từng nguồn. Dataset cuối có 190 train, 15 val và 16 test, ngoài ra còn 11 ô audit TIF riêng. Các ô kiểm thử đã được xem trong quá trình phát triển, không phải đánh giá mù.

## Mô hình và thư viện

Trọng số khởi tạo [YOLO26n-seg](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-seg.pt) và thư viện [Ultralytics](https://github.com/ultralytics/ultralytics) có điều khoản riêng theo dự án Ultralytics. Gói bàn giao giữ tệp giấy phép của bản thư viện đã cài và thông báo nguồn. Các thư viện còn lại giữ điều khoản của từng tác giả. V5 tiếp tục tinh chỉnh từ V4 trên dữ liệu nêu trên.
