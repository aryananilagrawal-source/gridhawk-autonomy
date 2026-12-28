"""Validate a trained power-line YOLO checkpoint and report Precision, Recall, mAP50, mAP50-95."""
import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", required=True)
    parser.add_argument("--data", default="datasets/powerline/data.yaml")
    args = parser.parse_args()

    if not Path(args.weights).exists():
        raise FileNotFoundError(f"Weights not found: {args.weights}")

    from ultralytics import YOLO

    model = YOLO(args.weights)
    metrics = model.val(data=args.data)
    summary = {
        "precision": float(metrics.box.mp),
        "recall": float(metrics.box.mr),
        "mAP50": float(metrics.box.map50),
        "mAP50_95": float(metrics.box.map),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
