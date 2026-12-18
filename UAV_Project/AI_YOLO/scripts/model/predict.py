
from pathlib import Path
from ultralytics import YOLO

# 1. Dùng trọng số tốt nhất của lần huấn luyện V1.
BASE_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = BASE_DIR / "runs/detect"
MODEL_PATH = RUNS_DIR / "uav_yolo26n_v1/weights/best.pt"

model = YOLO(str(MODEL_PATH))

# 2. Toàn bộ ảnh cắt, bao gồm cả ảnh huấn luyện và kiểm định.
SOURCE_DIR = BASE_DIR / "dataset/detection/images"

# 3. Chạy dự đoán
results = model.predict(
    source=str(SOURCE_DIR),
    imgsz=640,
    conf=0.15,
    iou=0.5,
    save=True,
    save_txt=True,
    save_conf=True,
    device="cpu",
    project=str(RUNS_DIR),
    name="uav_prediction_v1_replay",
    exist_ok=False
)

# 4. Thống kê kết quả
class_names = model.names
total = {}

for result in results:
    for cls_id in result.boxes.cls.tolist():
        class_name = class_names[int(cls_id)]
        total[class_name] = total.get(class_name, 0) + 1

print("\n===== PREDICTION REPORT =====")

for name in class_names.values():
    print(f"{name}: {total.get(name, 0)}")

print("\nOutput:")
print(model.predictor.save_dir)
