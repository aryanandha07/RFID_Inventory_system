"""Live DQN inference service with Q-value explainability and autopilot execution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from stable_baselines3 import DQN

from nexus.db import list_products, record_scan
from nexus.rl.env import ACTION_LABELS, ACTION_QUANTITIES, build_observation


def _softmax(values: list[float]) -> list[float]:
    arr = np.array(values, dtype=np.float64)
    shifted = arr - np.max(arr)
    exp_vals = np.exp(shifted)
    probs = exp_vals / np.sum(exp_vals)
    return [round(float(p), 4) for p in probs]


class NexusAIAgent:
    """Wraps the trained Stable-Baselines3 DQN policy for real-time warehouse decisions."""

    def __init__(self, model_path: str, benchmark_path: str | None = None) -> None:
        self.model_path = Path(model_path)
        self.benchmark_path = Path(benchmark_path) if benchmark_path else None
        self._model: DQN | None = None
        self._load_error: str | None = None
        self.reload()

    @property
    def model_loaded(self) -> bool:
        return self._model is not None

    def reload(self) -> bool:
        """Load or reload the serialized DQN checkpoint from disk."""
        if not self.model_path.exists():
            self._model = None
            self._load_error = f"Model checkpoint not found at {self.model_path}"
            return False
        try:
            self._model = DQN.load(str(self.model_path), device="cpu")
            self._load_error = None
            return True
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._model = None
            self._load_error = str(exc)
            return False

    def get_benchmarks(self) -> dict[str, Any] | None:
        """Load persisted training & evaluation benchmark summary if present."""
        if self.benchmark_path and self.benchmark_path.exists():
            try:
                return json.loads(self.benchmark_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return None
        return None

    def recommend_sku(self, product: dict[str, Any]) -> dict[str, Any]:
        """Compute optimal replenishment action and per-action Q-values for one SKU."""
        stock = int(product["stock_count"])
        threshold = int(product["threshold"])
        demand_ema = float(product.get("demand_ema", 4.0))
        pending = int(product.get("pending_order", 0))

        obs = build_observation(stock, threshold, demand_ema, pending)

        if self._model is not None:
            obs_tensor = torch.as_tensor(obs, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                q_tensor = self._model.policy.q_net(obs_tensor)
            q_values = [round(float(v), 3) for v in q_tensor.squeeze(0).tolist()]
            action_idx = int(np.argmax(q_values))
            confidences = _softmax(q_values)
            inference_mode = "dqn_neural_policy"
        else:
            # Graceful deterministic fallback if model artifact is unavailable
            deficit = threshold - stock
            if stock <= max(1, threshold // 2) or deficit >= 10:
                action_idx = 3 if demand_ema >= 6.0 else 2
            elif stock <= threshold:
                action_idx = 2 if demand_ema >= 4.5 else 1
            else:
                action_idx = 0
            q_values = [1.0 if i == action_idx else -0.5 for i in range(4)]
            confidences = _softmax(q_values)
            inference_mode = "heuristic_fallback"

        order_qty = ACTION_QUANTITIES[action_idx]
        best_q = q_values[action_idx]
        hold_q = q_values[0]

        if order_qty > 0:
            rationale = (
                f"Stock ({stock}) vs threshold ({threshold}) at EMA demand {demand_ema:.1f}/cycle; "
                f"recommends +{order_qty} units (Q={best_q:+.2f} vs Hold Q={hold_q:+.2f})."
            )
        else:
            rationale = (
                f"Stock ({stock}) safely covers threshold ({threshold}) and demand EMA ({demand_ema:.1f}); "
                f"hold recommended (Q={hold_q:+.2f})."
            )

        return {
            "rfid_tag": product["rfid_tag"],
            "item_name": product["item_name"],
            "stock_count": stock,
            "threshold": threshold,
            "demand_ema": round(demand_ema, 2),
            "action_id": action_idx,
            "action_label": ACTION_LABELS[action_idx],
            "recommended_qty": order_qty,
            "confidence": round(confidences[action_idx] * 100.0, 1),
            "q_values": {ACTION_LABELS[i]: q_values[i] for i in range(len(q_values))},
            "inference_mode": inference_mode,
            "rationale": rationale,
        }

    def recommend_portfolio(self, db_path: str) -> dict[str, Any]:
        """Generate AI replenishment recommendations across all warehouse SKUs."""
        products = list_products(db_path)
        recommendations = [self.recommend_sku(p) for p in products]
        actionable = [r for r in recommendations if r["recommended_qty"] > 0]
        return {
            "model_loaded": self.model_loaded,
            "model_path": str(self.model_path),
            "load_error": self._load_error,
            "total_skus": len(recommendations),
            "restocks_recommended": len(actionable),
            "total_units_recommended": sum(r["recommended_qty"] for r in actionable),
            "recommendations": recommendations,
        }

    def run_autopilot(self, db_path: str, rfid_tag: str | None = None) -> dict[str, Any]:
        """Execute DQN-recommended restocks atomically into SQLite with audit logs."""
        products = list_products(db_path)
        if rfid_tag:
            target = rfid_tag.strip().upper()
            products = [p for p in products if p["rfid_tag"] == target]
            if not products:
                raise KeyError(f"RFID tag '{target}' not found.")

        executed: list[dict[str, Any]] = []
        skipped: list[str] = []

        for product in products:
            rec = self.recommend_sku(product)
            qty = rec["recommended_qty"]
            if qty <= 0:
                skipped.append(product["rfid_tag"])
                continue
            scan_res = record_scan(
                db_path=db_path,
                rfid_tag=product["rfid_tag"],
                action="RESTOCK_AI",
                quantity=qty,
                source="DQN_AUTOPILOT",
                gate_id="AI-CORE",
                rssi=-35,
                notes=f"DQN {rec['action_label']} (conf {rec['confidence']}%)",
            )
            executed.append(
                {
                    "rfid_tag": product["rfid_tag"],
                    "item_name": product["item_name"],
                    "added_units": qty,
                    "new_stock": scan_res["product"]["stock_count"],
                    "confidence": rec["confidence"],
                }
            )

        return {
            "model_loaded": self.model_loaded,
            "executed_count": len(executed),
            "skipped_count": len(skipped),
            "executed": executed,
            "skipped": skipped,
        }
