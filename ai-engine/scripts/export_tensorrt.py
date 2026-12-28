"""Export a trained .pt YOLO model to NVIDIA TensorRT (.engine)."""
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
    out = model.export(format="engine", half=True)
    print(f"Exported TensorRT engine to: {out}")


if __name__ == "__main__":
    main()
