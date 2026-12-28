"""
Generate a synthetic UAV inspection & telemetry reasoning corpus and train a PyTorch
neural AI Inspection Agent (InspectionAgentNet) to classify operational risk & recommend actions.
"""
import json
import random
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

ACTIONS = [
    "CONTINUE_NOMINAL_INSPECTION",
    "SCHEDULE_MAINTENANCE_REVIEW",
    "DISPATCH_URGENT_CREW_AND_REROUTE",
    "EXECUTE_LOCAL_AVOIDANCE_REPLAN",
    "SWITCH_TO_VIO_AND_HOLD",
    "TRIGGER_DETERMINISTIC_RTH",
]


class InspectionAgentNet(nn.Module):
    def __init__(self, in_features: int = 7, num_actions: int = len(ACTIONS)):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 48),
            nn.ReLU(),
            nn.Linear(48, 32),
            nn.ReLU(),
            nn.Linear(32, num_actions),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def generate_agent_corpus(out_path: Path, n_samples: int = 1200, seed: int = 42) -> tuple[torch.Tensor, torch.Tensor]:
    rng = random.Random(seed)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    xs, ys = [], []
    lines = []

    for _ in range(n_samples):
        defect_sev = rng.choice([0.0, 0.33, 0.66, 1.0])  # none, minor, major, critical
        conf = rng.uniform(0.45, 0.99) if defect_sev > 0 else 0.0
        battery = rng.uniform(10.0, 100.0)
        obstacle_m = rng.uniform(2.0, 40.0)
        loc_conf = rng.uniform(0.25, 0.99)
        wind_ms = rng.uniform(0.0, 18.0)
        thermal_idx = rng.uniform(0.2, 0.98) if defect_sev >= 0.66 else rng.uniform(0.1, 0.5)

        if battery <= 20.0:
            label = 5  # TRIGGER_DETERMINISTIC_RTH
        elif loc_conf < 0.60:
            label = 4  # SWITCH_TO_VIO_AND_HOLD
        elif obstacle_m < 8.0:
            label = 3  # EXECUTE_LOCAL_AVOIDANCE_REPLAN
        elif defect_sev == 1.0 and conf >= 0.65:
            label = 2  # DISPATCH_URGENT_CREW_AND_REROUTE
        elif defect_sev >= 0.33:
            label = 1  # SCHEDULE_MAINTENANCE_REVIEW
        else:
            label = 0  # CONTINUE_NOMINAL_INSPECTION

        feat = [
            defect_sev,
            conf,
            battery / 100.0,
            min(1.0, obstacle_m / 40.0),
            loc_conf,
            wind_ms / 20.0,
            thermal_idx,
        ]
        xs.append(feat)
        ys.append(label)
        lines.append(json.dumps({
            "defect_severity": defect_sev,
            "detection_confidence": round(conf, 3),
            "battery_pct": round(battery, 1),
            "obstacle_distance_m": round(obstacle_m, 1),
            "localization_confidence": round(loc_conf, 3),
            "wind_ms": round(wind_ms, 1),
            "thermal_index": round(thermal_idx, 3),
            "recommended_action": ACTIONS[label],
        }))

    out_path.write_text("\n".join(lines) + "\n")
    return torch.tensor(xs, dtype=torch.float32), torch.tensor(ys, dtype=torch.long)


def train_agent(corpus_path: Path, weights_out: Path, epochs: int = 35) -> dict:
    X, y = generate_agent_corpus(corpus_path)
    split = int(len(X) * 0.8)
    train_ds = TensorDataset(X[:split], y[:split])
    val_X, val_y = X[split:], y[split:]

    model = InspectionAgentNet()
    opt = torch.optim.Adam(model.parameters(), lr=1e-2)
    loss_fn = nn.CrossEntropyLoss()

    for _ in range(epochs):
        for bx, by in DataLoader(train_ds, batch_size=64, shuffle=True):
            opt.zero_grad()
            loss = loss_fn(model(bx), by)
            loss.backward()
            opt.step()

    model.eval()
    with torch.no_grad():
        preds = model(val_X).argmax(dim=1)
        val_acc = float((preds == val_y).float().mean().item())

    weights_out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "state_dict": model.state_dict(),
        "actions": ACTIONS,
        "val_accuracy": round(val_acc, 4),
        "train_samples": split,
        "val_samples": len(val_X),
    }, weights_out)

    sd = model.state_dict()
    (weights_out.parent / "inspection_agent_weights.json").write_text(json.dumps({
        "actions": ACTIONS,
        "val_accuracy": round(val_acc, 4),
        "train_samples": split,
        "val_samples": len(val_X),
        "w0": sd["net.0.weight"].tolist(),
        "b0": sd["net.0.bias"].tolist(),
        "w2": sd["net.2.weight"].tolist(),
        "b2": sd["net.2.bias"].tolist(),
        "w4": sd["net.4.weight"].tolist(),
        "b4": sd["net.4.bias"].tolist(),
    }))

    metrics = {
        "model": "InspectionAgentNet (PyTorch MLP)",
        "train_samples": split,
        "val_samples": len(val_X),
        "val_accuracy": round(val_acc, 4),
        "weights_path": str(weights_out),
        "corpus_path": str(corpus_path),
    }
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    train_agent(
        Path("datasets/agent_corpus.jsonl"),
        Path("models/weights/inspection_agent.pt"),
    )
