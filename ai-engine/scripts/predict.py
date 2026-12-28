"""Batch inference script for power-line inspection imagery."""
import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--conf", type=float, default=0.45)
    args = parser.parse_args()

    if not Path(args.weights).exists():
        raise FileNotFoundError(f"Weights not found: {args.weights}")

    from ultralytics import YOLO

    model = YOLO(args.weights)
    model.predict(source=args.source, conf=args.conf, save=True)


if __name__ == "__main__":
    main()
