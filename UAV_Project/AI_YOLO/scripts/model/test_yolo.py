
"""Kiểm tra trọng số cục bộ và suy luận một ảnh, không lưu dự đoán."""
from pathlib import Path

import yaml
from ultralytics import YOLO


def main():
    root = Path(__file__).resolve().parents[2]
    pretrained = root / "weights/yolo26n.pt"
    checkpoint = root / "runs/detect/uav_yolo26n_v1/weights/best.pt"
    sample = root / "dataset/detection/images/tile_x04096_y00512.png"
    config = root / "dataset/detection_ready/data.yaml"
    for path in (pretrained, checkpoint, sample, config):
        if not path.is_file():
            raise FileNotFoundError(path)
    YOLO(str(pretrained)).info()
    model = YOLO(str(checkpoint))
    names = yaml.safe_load(config.read_text(encoding="utf-8"))["names"]
    if model.task != "detect" or model.names != names:
        raise ValueError(f"Trọng số và cấu hình lớp không khớp: {model.names}")
    print("Lớp V1:", model.names)
    result, = model.predict(source=str(sample), imgsz=640, conf=0.15, iou=0.5,
                            device="cpu", save=False, save_txt=False, verbose=False)
    print(f"{sample.name}: {len(result.boxes)} dự đoán")
    for box in result.boxes:
        print(model.names[int(box.cls.item())], round(box.conf.item(), 4))


if __name__ == "__main__":
    main()
