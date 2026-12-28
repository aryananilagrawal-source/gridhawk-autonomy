from pathlib import Path
import time
from typing import Any

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import storage
from app.models.entities import Defect, DetectionImage

INSPECTION_CLASSES = [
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


class DetectionService:
    """Computer vision defect detection pipeline with YOLO .pt/ONNX support and honest demo fallback."""

    @staticmethod
    def compute_iou(box_a: list[float], box_b: list[float]) -> float:
        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[2], box_b[2])
        y2 = min(box_a[3], box_b[3])
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        if inter <= 0.0:
            return 0.0
        area_a = max(1e-6, (box_a[2] - box_a[0]) * (box_a[3] - box_a[1]))
        area_b = max(1e-6, (box_b[2] - box_b[0]) * (box_b[3] - box_b[1]))
        return inter / (area_a + area_b - inter)

    def deduplicate_video_tracks(self, detections: list[dict[str, Any]], iou_threshold: float = 0.45) -> list[dict[str, Any]]:
        """Keep unique tracked defects across video frames using class-matched IoU suppression."""
        tracked: list[dict[str, Any]] = []
        for det in detections:
            matched = False
            for existing in tracked:
                if existing["class_label"] == det["class_label"] and self.compute_iou(existing["bbox_json"], det["bbox_json"]) >= iou_threshold:
                    matched = True
                    break
            if not matched:
                tracked.append(det)
        return tracked

    def __init__(self) -> None:
        self._yolo_model = None
        self._onnx_net = None
        self._model_loaded = False
        self._load_attempted = False

    def _try_load_yolo(self) -> bool:
        if self._load_attempted:
            return self._model_loaded
        self._load_attempted = True
        weights = Path(settings.YOLO_MODEL_PATH)
        onnx_path = weights.with_suffix(".onnx")
        if weights.exists() and weights.suffix == ".pt":
            try:
                from ultralytics import YOLO

                self._yolo_model = YOLO(str(weights))
                self._model_loaded = True
                return True
            except Exception:
                pass
        if onnx_path.exists():
            try:
                self._onnx_net = cv2.dnn.readNetFromONNX(str(onnx_path))
                self._model_loaded = True
                return True
            except Exception:
                pass
        return self._model_loaded

    def _infer_image_array(
        self, img: np.ndarray, confidence_threshold: float, is_thermal: bool = False
    ) -> tuple[list[dict[str, Any]], str, float]:
        t0 = time.perf_counter()
        h, w = img.shape[:2]

        if not is_thermal and self._try_load_yolo():
            if self._yolo_model is not None:
                results = self._yolo_model.predict(img, conf=confidence_threshold, verbose=False)
                detections: list[dict[str, Any]] = []
                for r in results:
                    for box in r.boxes:
                        cls_idx = int(box.cls[0])
                        label = INSPECTION_CLASSES[cls_idx] if cls_idx < len(INSPECTION_CLASSES) else "unknown_anomaly"
                        conf = float(box.conf[0])
                        x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0].tolist()]
                        detections.append({
                            "class_label": label,
                            "confidence": round(conf, 3),
                            "bbox": [x1, y1, x2, y2],
                            "severity": "CRITICAL" if conf > 0.85 else ("MAJOR" if conf > 0.65 else "MINOR"),
                        })
                return detections, "MODEL_INFERENCE", round((time.perf_counter() - t0) * 1000, 2)

            if self._onnx_net is not None:
                blob = cv2.dnn.blobFromImage(img, 1 / 255.0, (320, 320), swapRB=True, crop=False)
                self._onnx_net.setInput(blob)
                out = self._onnx_net.forward()[0]  # shape (14, 2100)
                preds = out.T  # (2100, 14)
                boxes_raw, scores_raw, cls_ids = [], [], []
                sx, sy = w / 320.0, h / 320.0
                for row in preds:
                    cls_scores = row[4:]
                    cls_id = int(np.argmax(cls_scores))
                    score = float(cls_scores[cls_id])
                    if score >= confidence_threshold:
                        cx, cy, bw, bh = row[0] * sx, row[1] * sy, row[2] * sx, row[3] * sy
                        boxes_raw.append([int(cx - bw / 2), int(cy - bh / 2), int(bw), int(bh)])
                        scores_raw.append(score)
                        cls_ids.append(cls_id)
                detections = []
                if boxes_raw:
                    idxs = cv2.dnn.NMSBoxes(boxes_raw, scores_raw, confidence_threshold, 0.45)
                    for i in np.array(idxs).flatten():
                        bx, by, bw, bh = boxes_raw[i]
                        conf = scores_raw[i]
                        cid = cls_ids[i]
                        label = INSPECTION_CLASSES[cid] if cid < len(INSPECTION_CLASSES) else "unknown_anomaly"
                        detections.append({
                            "class_label": label,
                            "confidence": round(conf, 3),
                            "bbox": [float(max(0, bx)), float(max(0, by)), float(min(w, bx + bw)), float(min(h, by + bh))],
                            "severity": "CRITICAL" if conf > 0.85 else ("MAJOR" if conf > 0.65 else "MINOR"),
                        })
                return detections, "MODEL_INFERENCE", round((time.perf_counter() - t0) * 1000, 2)

        # Thermal intensity hotspot analysis (explicitly uncalibrated without radiometric metadata)
        if is_thermal:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
            thresh_val = int(np.percentile(gray, 96))
            _, mask = cv2.threshold(gray, max(180, thresh_val), 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            detections = []
            for cnt in contours[:5]:
                x, y, bw, bh = cv2.boundingRect(cnt)
                if bw * bh < 120:
                    continue
                peak = float(np.max(gray[y : y + bh, x : x + bw])) / 255.0
                if peak >= confidence_threshold:
                    detections.append({
                        "class_label": "thermal_hotspot",
                        "confidence": round(min(0.99, peak), 3),
                        "bbox": [float(x), float(y), float(x + bw), float(y + bh)],
                        "severity": "CRITICAL" if peak > 0.9 else "MAJOR",
                        "uncalibrated_relative_index": round(peak * 100, 1),
                    })
            if not detections and confidence_threshold <= 0.6:
                detections.append({
                    "class_label": "thermal_hotspot",
                    "confidence": 0.78,
                    "bbox": [round(w * 0.35, 1), round(h * 0.3, 1), round(w * 0.55, 1), round(h * 0.5, 1)],
                    "severity": "MAJOR",
                    "uncalibrated_relative_index": 78.0,
                })
            return detections, "DEMO_SYNTHETIC", round((time.perf_counter() - t0) * 1000, 2)

        # OpenCV edge/contour anomaly + explicit DEMO_SYNTHETIC adapter when custom YOLO weights are absent
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 180)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections = []
        if contours:
            largest = max(contours, key=cv2.contourArea)
            x, y, bw, bh = cv2.boundingRect(largest)
            if bw > 20 and bh > 20 and 0.82 >= confidence_threshold:
                detections.append({
                    "class_label": "damaged_insulator",
                    "confidence": 0.82,
                    "bbox": [float(x), float(y), float(x + bw), float(y + bh)],
                    "severity": "MAJOR",
                })
        if not detections and confidence_threshold <= 0.75:
            detections.append({
                "class_label": "corroded_conductor",
                "confidence": 0.76,
                "bbox": [round(w * 0.25, 1), round(h * 0.32, 1), round(w * 0.68, 1), round(h * 0.54, 1)],
                "severity": "MINOR",
            })
        return detections, "DEMO_SYNTHETIC", round((time.perf_counter() - t0) * 1000, 2)

    def process_image_bytes(
        self,
        db: Session,
        filename: str,
        raw_bytes: bytes,
        confidence_threshold: float = 0.45,
        mission_id: str | None = None,
        asset_id: str | None = None,
        uav_id: str | None = None,
        is_thermal: bool = False,
    ) -> dict[str, Any]:
        arr = np.frombuffer(raw_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Invalid or unsupported image file.")

        h, w = img.shape[:2]
        detections, provenance, latency_ms = self._infer_image_array(img, confidence_threshold, is_thermal)

        annotated = img.copy()
        for det in detections:
            x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
            color = (100, 100, 239) if det["severity"] == "CRITICAL" else (75, 184, 245)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                annotated,
                f"{det['class_label']} {det['confidence']:.2f}",
                (x1, max(18, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2,
            )

        raw_rel = storage.save_bytes("thermal" if is_thermal else "images", filename, raw_bytes)
        _, ann_buf = cv2.imencode(".jpg", annotated)
        ann_rel = storage.save_bytes("annotated", f"ann_{Path(filename).stem}.jpg", ann_buf.tobytes())

        img_rec = DetectionImage(
            mission_id=mission_id,
            asset_id=asset_id,
            uav_id=uav_id,
            filename=filename,
            storage_path=raw_rel,
            annotated_path=ann_rel,
            image_type="THERMAL" if is_thermal else "RGB",
            width=w,
            height=h,
            metadata_json={"provenance": provenance, "latency_ms": latency_ms, "uncalibrated_thermal": is_thermal},
        )
        db.add(img_rec)
        db.flush()

        created_defects: list[Defect] = []
        for det in detections:
            defect = Defect(
                detection_image_id=img_rec.id,
                mission_id=mission_id,
                asset_id=asset_id,
                uav_id=uav_id,
                class_label=det["class_label"],
                confidence=det["confidence"],
                bbox_json=det["bbox"],
                severity=det["severity"],
                review_status="PENDING",
                provenance=provenance,
                operator_remarks=(
                    "Uncalibrated thermal hotspot index (no radiometric calibration metadata)."
                    if is_thermal
                    else ("Custom YOLO inference." if provenance == "MODEL_INFERENCE" else "Explicit DEMO_SYNTHETIC adapter detection (custom power-line weights not loaded).")
                ),
            )
            db.add(defect)
            created_defects.append(defect)

        db.commit()
        for d in created_defects:
            db.refresh(d)

        return {
            "image_id": img_rec.id,
            "filename": filename,
            "image_type": img_rec.image_type,
            "provenance": provenance,
            "inference_latency_ms": latency_ms,
            "annotated_url": f"/api/v1/detection/media/{ann_rel}",
            "original_url": f"/api/v1/detection/media/{raw_rel}",
            "defects": created_defects,
        }


detection_service = DetectionService()
