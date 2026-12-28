# AI Model Documentation — AERO-GRID Edge Perception

## 1. Inspection Defect Taxonomy

1. `damaged_insulator`
2. `cracked_insulator`
3. `corroded_conductor`
4. `broken_conductor`
5. `loose_damaged_hardware`
6. `tower_structural_damage`
7. `vegetation_encroachment`
8. `foreign_object_near_line`
9. `thermal_hotspot`
10. `unknown_anomaly`

## 2. Inference Pipeline & Honesty Policy

- **Real YOLO Mode**: When a custom-trained `.pt` (or exported `.onnx`) checkpoint exists at `YOLO_MODEL_PATH`, `DetectionService` loads it via Ultralytics YOLO / ONNX Runtime, runs preprocessing, NMS, confidence thresholding, and returns `provenance="MODEL_INFERENCE"`.
- **Demo Fallback Mode**: Generic COCO weights cannot detect power-line insulator cracks or conductor corrosion. When no custom power-line weights are present, the system runs a deterministic OpenCV visual anomaly + synthetic demonstration adapter labeled `provenance="DEMO_SYNTHETIC"`.
- **Metrics Policy**: `precision`, `recall`, `mAP50`, and `mAP50_95` remain `null` (`"Not evaluated — no labeled validation dataset loaded"`) until `ai-engine/scripts/validate.py` is run against a real labeled dataset.
- **Thermal Policy**: Thermal hotspot detection operates on uploaded thermal/grayscale intensity maps. Without calibrated radiometric metadata, temperature values are marked `uncalibrated_relative_index`.

## 3. Training & Export Pipeline (`ai-engine/`)

```
ai-engine/
  datasets/powerline/
    images/{train,val,test}/
    labels/{train,val,test}/
    data.yaml
  scripts/
    train.py          # Ultralytics YOLOv8/v11 training
    validate.py       # Computes Precision, Recall, mAP50, mAP50-95
    predict.py        # Batch inference
    export_onnx.py    # Export .pt -> .onnx
    export_tensorrt.py# Export .pt -> .engine (requires NVIDIA TensorRT)
```
