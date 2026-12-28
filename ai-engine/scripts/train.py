"""Train a custom YOLOv8/v11 power-line defect detection model."""
import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="datasets/powerline/data.yaml")
    parser.add_argument("--model", default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset config not found: {data_path}")

    from ultralytics import YOLO
    import yaml

    cfg = yaml.safe_load(data_path.read_text())
    cfg["path"] = str(data_path.parent.resolve())
    resolved_yaml = data_path.parent / "data_resolved.yaml"
    resolved_yaml.write_text(yaml.safe_dump(cfg, sort_keys=False))

    model = YOLO(args.model)
    model.train(data=str(resolved_yaml), epochs=args.epochs, imgsz=args.imgsz, project="runs", name="powerline", exist_ok=True)


if __name__ == "__main__":
    main()
