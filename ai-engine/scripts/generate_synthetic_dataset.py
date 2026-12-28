"""
Generate a labeled synthetic power-line infrastructure defect dataset in YOLO format.
Produces images/{train,val,test} and labels/{train,val,test} under ai-engine/datasets/powerline/.
"""
import argparse
import json
import random
from pathlib import Path

import cv2
import numpy as np

CLASSES = [
    "damaged_insulator",
    "cracked_insulator",
    "corroded_conductor",
    "broken_conductor",
    "loose_damaged_hardware",
    "tower_structural_damage",
    "vegetation_encroachment",
    "foreign_object_near_line",
    "thermal_hotspot",
    "unknown_anomaly",
]


def _draw_background(rng: random.Random, w: int, h: int) -> np.ndarray:
    sky_top = (rng.randint(15, 45), rng.randint(25, 65), rng.randint(45, 95))
    sky_bot = (rng.randint(40, 80), rng.randint(60, 100), rng.randint(80, 130))
    img = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        t = y / max(1, h - 1)
        color = [int(sky_top[c] * (1 - t) + sky_bot[c] * t) for c in range(3)]
        img[y, :] = color

    # Lattice tower silhouette
    cx = rng.randint(int(w * 0.2), int(w * 0.8))
    cv2.line(img, (cx - 70, h - 20), (cx, 60), (130, 145, 165), 3)
    cv2.line(img, (cx + 70, h - 20), (cx, 60), (130, 145, 165), 3)
    cv2.line(img, (cx - 95, 150), (cx + 95, 150), (150, 165, 185), 3)
    cv2.line(img, (cx - 75, 240), (cx + 75, 240), (140, 155, 175), 2)

    # Conductors
    for y_off in (152, 242):
        cv2.line(img, (0, y_off + rng.randint(-8, 8)), (w, y_off + rng.randint(-8, 8)), (185, 200, 215), 2)
    return img


def _draw_defect(img: np.ndarray, cls_id: int, rng: random.Random) -> tuple[int, int, int, int]:
    h, w = img.shape[:2]
    bw = rng.randint(52, 96)
    bh = rng.randint(44, 88)
    x1 = rng.randint(24, w - bw - 24)
    y1 = rng.randint(36, h - bh - 24)
    x2, y2 = x1 + bw, y1 + bh
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

    if cls_id in (0, 1):  # insulator
        for i in range(4):
            cv2.ellipse(img, (cx, y1 + 12 + i * 12), (18, 6), 0, 0, 360, (210, 220, 235), -1)
        color = (50, 60, 235) if cls_id == 0 else (70, 140, 245)
        cv2.line(img, (x1 + 8, y1 + 8), (x2 - 8, y2 - 8), color, 4)
        cv2.circle(img, (cx, cy), 10, color, 2)
    elif cls_id in (2, 3):  # conductor
        col = (40, 120, 220) if cls_id == 2 else (50, 50, 245)
        cv2.line(img, (x1, cy), (cx - 6, cy), col, 5)
        if cls_id == 2:
            cv2.line(img, (cx - 6, cy), (x2, cy), col, 5)
        else:
            cv2.line(img, (cx + 10, cy + 12), (x2, cy + 20), col, 4)
    elif cls_id == 4:  # loose hardware
        cv2.rectangle(img, (cx - 16, cy - 16), (cx + 16, cy + 16), (220, 180, 60), -1)
        cv2.line(img, (cx, cy), (cx + 22, cy + 24), (240, 200, 80), 3)
    elif cls_id == 5:  # tower structural damage
        cv2.line(img, (x1 + 10, y1 + 10), (x2 - 10, y2 - 10), (60, 90, 235), 5)
        cv2.line(img, (x2 - 10, y1 + 10), (x1 + 10, y2 - 10), (60, 90, 235), 3)
    elif cls_id == 6:  # vegetation encroachment
        for _ in range(8):
            cv2.circle(img, (cx + rng.randint(-18, 18), cy + rng.randint(-14, 14)), rng.randint(10, 18), (60, 175, 75), -1)
    elif cls_id == 7:  # foreign object
        cv2.polygon if False else None
        pts = np.array([[cx, y1 + 8], [x2 - 8, cy], [cx, y2 - 8], [x1 + 8, cy]])
        cv2.fillPoly(img, [pts], (235, 190, 50))
    elif cls_id == 8:  # thermal hotspot
        cv2.circle(img, (cx, cy), min(bw, bh) // 3, (40, 80, 255), -1)
        cv2.circle(img, (cx, cy), min(bw, bh) // 5, (140, 230, 255), -1)
    else:  # unknown anomaly
        cv2.rectangle(img, (x1 + 10, y1 + 10), (x2 - 10, y2 - 10), (200, 80, 220), 3)
        cv2.circle(img, (cx, cy), 8, (200, 80, 220), -1)

    return x1, y1, x2, y2


def generate_dataset(root: Path, n_train: int, n_val: int, n_test: int, seed: int = 42) -> dict:
    rng = random.Random(seed)
    w, h = 416, 416
    splits = [("train", n_train), ("val", n_val), ("test", n_test)]
    stats = {"classes": CLASSES, "splits": {}, "seed": seed}

    for split, count in splits:
        img_dir = root / "images" / split
        lbl_dir = root / "labels" / split
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)

        class_counts = {c: 0 for c in CLASSES}
        for i in range(count):
            img = _draw_background(rng, w, h)
            cls_id = i % len(CLASSES)
            x1, y1, x2, y2 = _draw_defect(img, cls_id, rng)
            class_counts[CLASSES[cls_id]] += 1

            xc = ((x1 + x2) / 2.0) / w
            yc = ((y1 + y2) / 2.0) / h
            bw = (x2 - x1) / w
            bh = (y2 - y1) / h

            stem = f"syn_{split}_{i:04d}"
            cv2.imwrite(str(img_dir / f"{stem}.jpg"), img)
            (lbl_dir / f"{stem}.txt").write_text(f"{cls_id} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}\n")

        stats["splits"][split] = {"total": count, "per_class": class_counts}

    (root / "dataset_stats.json").write_text(json.dumps(stats, indent=2))
    return stats


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="datasets/powerline")
    parser.add_argument("--train", type=int, default=120)
    parser.add_argument("--val", type=int, default=30)
    parser.add_argument("--test", type=int, default=20)
    args = parser.parse_args()
    stats = generate_dataset(Path(args.out), args.train, args.val, args.test)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
