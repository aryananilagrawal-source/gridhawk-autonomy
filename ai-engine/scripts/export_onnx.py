"""Export a trained .pt YOLO model to ONNX format."""
import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", required=True)
    args = parser.parse_args()

    if not Path(args.weights).exists():
        raise FileNotFoundError(f"Weights not found: {args.weights}")

    from ultralytics import YOLO

    model = YOLO(args.weights)
    out = model.export(format="onnx", dynamic=True)
    print(f"Exported ONNX model to: {out}")


if __name__ == "__main__":
    main()
