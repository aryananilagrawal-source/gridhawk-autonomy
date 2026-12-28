import json
from pathlib import Path
from typing import Any

import numpy as np

from app.schemas.common import SafetyValidateIn
from app.services.safety_service import safety_service


class AIAgentService:
    """
    Autonomous AI Inspection Reasoning Agent trained on synthetic UAV inspection corpus.
    Produces risk assessments and advisory actions, always gated by deterministic SafetyService.
    """

    def __init__(self) -> None:
        self.weights_json = Path("../ai-engine/models/weights/inspection_agent_weights.json")
        self._model_meta: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any] | None:
        if self._model_meta is not None:
            return self._model_meta
        if self.weights_json.exists():
            self._model_meta = json.loads(self.weights_json.read_text())
        return self._model_meta

    def analyze(
        self,
        db,
        defect_severity: str,
        detection_confidence: float,
        battery_pct: float,
        obstacle_distance_m: float,
        localization_confidence: float,
        wind_ms: float = 6.0,
        thermal_index: float = 0.35,
    ) -> dict[str, Any]:
        sev_map = {"NONE": 0.0, "MINOR": 0.33, "MAJOR": 0.66, "CRITICAL": 1.0}
        sev_val = sev_map.get(defect_severity.upper(), 0.33)

        x = np.array(
            [
                sev_val,
                detection_confidence,
                battery_pct / 100.0,
                min(1.0, obstacle_distance_m / 40.0),
                localization_confidence,
                wind_ms / 20.0,
                thermal_index,
            ],
            dtype=np.float32,
        )

        meta = self._load()
        if meta:
            # Exact forward pass of trained 3-layer PyTorch MLP (InspectionAgentNet)
            h = np.maximum(0.0, x @ np.array(meta["w0"]).T + np.array(meta["b0"]))
            h = np.maximum(0.0, h @ np.array(meta["w2"]).T + np.array(meta["b2"]))
            logits = h @ np.array(meta["w4"]).T + np.array(meta["b4"])
            exp = np.exp(logits - np.max(logits))
            probs = exp / np.sum(exp)
            idx = int(np.argmax(probs))
            recommended = meta["actions"][idx]
            confidence = round(float(probs[idx]), 4)
            provenance = f"TRAINED_PYTORCH_AGENT (val_acc={meta.get('val_accuracy')})"
        else:
            recommended = "SCHEDULE_MAINTENANCE_REVIEW"
            confidence = 0.75
            provenance = "FALLBACK_HEURISTIC"

        # Mandatory deterministic safety gate — AI never bypasses SafetyService
        safety_res = safety_service.validate_action(
            db,
            SafetyValidateIn(
                proposed_altitude_m=50.0,
                battery_pct=battery_pct,
                obstacle_distance_m=obstacle_distance_m,
                localization_confidence=localization_confidence,
                comms_latency_ms=40.0,
                within_geofence=True,
                action_type=recommended,
            ),
        )

        return {
            "agent_recommendation": recommended,
            "agent_confidence": confidence,
            "provenance": provenance,
            "safety_gate_result": safety_res.validation_result,
            "safety_gate_reason": safety_res.reason,
            "final_authorized_action": (
                safety_res.recommended_action
                if safety_res.validation_result != "APPROVED"
                else recommended
            ),
        }


ai_agent_service = AIAgentService()
