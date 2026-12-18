
from pathlib import Path
from ultralytics import YOLO

# ==========================================
# 1. PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]
PRETRAINED = BASE_DIR / "weights/yolo26n.pt"

DATASET_DIR = BASE_DIR / "dataset" / "detection_ready"
DATA_YAML = DATASET_DIR / "data.yaml"

RUNS_DIR = BASE_DIR / "runs" / "detect"

# ==========================================
# 2. VERIFY DATASET
# ==========================================

train_images = list(
    (DATASET_DIR / "images" / "train").glob("*.png")
)

val_images = list(
    (DATASET_DIR / "images" / "val").glob("*.png")
)

train_labels = list(
    (DATASET_DIR / "labels" / "train").glob("*.txt")
)

val_labels = list(
    (DATASET_DIR / "labels" / "val").glob("*.txt")
)

print("DATASET CHECK")
print("Train images:", len(train_images))
print("Train labels:", len(train_labels))
print("Validation images:", len(val_images))
print("Validation labels:", len(val_labels))

if len(train_images) != 16 or len(val_images) != 4:
    raise RuntimeError(
        "Dataset does not match the expected 16/4 split."
    )

if len(train_labels) != len(train_images):
    raise RuntimeError("Train image/label count mismatch.")

if len(val_labels) != len(val_images):
    raise RuntimeError("Validation image/label count mismatch.")

print("\nDataset YAML:")
print(DATA_YAML.read_text(encoding="utf-8"))

# ==========================================
# 3. LOAD PRETRAINED MODEL
# ==========================================

if not PRETRAINED.is_file():
    raise FileNotFoundError(PRETRAINED)
model = YOLO(str(PRETRAINED))

# ==========================================
# 4. TRAIN
# ==========================================

results = model.train(
    data=str(DATA_YAML),

    epochs=100,
    patience=20,
    imgsz=640,
    batch=4,

    device="cpu",
    workers=0,

    optimizer="auto",
    pretrained=True,

    # Data augmentation suitable for aerial imagery
    degrees=10.0,
    translate=0.05,
    scale=0.30,
    fliplr=0.5,
    flipud=0.5,
    mosaic=0.5,
    close_mosaic=10,

    # Output
    project=str(RUNS_DIR),
    name="uav_yolo26n_v1_replay",
    exist_ok=False,

    save=True,
    save_period=10,
    plots=True,
    verbose=True
)

print("\nTRAINING COMPLETED")
print("Results directory:")
print(model.trainer.save_dir)
