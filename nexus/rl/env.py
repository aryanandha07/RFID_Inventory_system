"""Decoupled Gymnasium MDP for stochastic warehouse inventory replenishment."""

from __future__ import annotations

from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces

MAX_CAPACITY = 80.0
MAX_DEMAND_EMA = 15.0
MAX_PENDING = 30.0

ACTION_QUANTITIES: dict[int, int] = {
    0: 0,
    1: 5,
    2: 15,
    3: 30,
}

ACTION_LABELS: dict[int, str] = {
    0: "Hold (0 units)",
    1: "Micro Restock (+5)",
    2: "Standard Restock (+15)",
    3: "Bulk Restock (+30)",
}


def build_observation(
    stock_count: float,
    threshold: float,
    demand_ema: float,
    pending_order: float = 0.0,
) -> np.ndarray:
    """Map warehouse SKU state into the normalized 5D float32 observation vector."""
    stock_norm = float(np.clip(stock_count / MAX_CAPACITY, 0.0, 1.0))
    threshold_norm = float(np.clip(threshold / MAX_CAPACITY, 0.0, 1.0))
    demand_norm = float(np.clip(demand_ema / MAX_DEMAND_EMA, 0.0, 1.0))
    pending_norm = float(np.clip(pending_order / MAX_PENDING, 0.0, 1.0))
    ratio = float(np.clip((stock_count / max(float(threshold), 1.0)) / 4.0, 0.0, 1.0))
    return np.array(
        [stock_norm, threshold_norm, demand_norm, pending_norm, ratio],
        dtype=np.float32,
    )


class NexusInventoryEnv(gym.Env):
    """Stochastic single-SKU warehouse replenishment environment with 1-step lead time.

    Observation Space (Box[0, 1]^5):
        [stock_norm, threshold_norm, demand_ema_norm, pending_order_norm, stock_to_threshold]

    Action Space (Discrete(4)):
        0 -> Hold (0 units)
        1 -> Micro Restock (+5 units)
        2 -> Standard Restock (+15 units)
        3 -> Bulk Restock (+30 units)
    """

    metadata = {"render_modes": []}

    def __init__(self, max_steps: int = 90) -> None:
        super().__init__()
        self.max_steps = max_steps
        self.action_space = spaces.Discrete(len(ACTION_QUANTITIES))
        self.observation_space = spaces.Box(
            low=0.0, high=1.0, shape=(5,), dtype=np.float32
        )

        self.stock: int = 20
        self.threshold: int = 8
        self.base_demand: float = 4.5
        self.demand_ema: float = 4.5
        self.pending_order: int = 0
        self.step_count: int = 0

    def _get_obs(self) -> np.ndarray:
        return build_observation(
            stock_count=self.stock,
            threshold=self.threshold,
            demand_ema=self.demand_ema,
            pending_order=self.pending_order,
        )

    def reset(
        self, *, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        opts = options or {}

        self.threshold = int(opts.get("threshold", self.np_random.integers(6, 15)))
        self.base_demand = float(opts.get("base_demand", self.np_random.uniform(3.2, 6.8)))
        self.stock = int(opts.get("initial_stock", self.np_random.integers(10, 32)))
        self.demand_ema = self.base_demand
        self.pending_order = 0
        self.step_count = 0

        return self._get_obs(), {
            "threshold": self.threshold,
            "base_demand": self.base_demand,
        }

    def step(
        self, action: int
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        if not self.action_space.contains(int(action)):
            raise ValueError(f"Invalid action {action}; expected 0..{len(ACTION_QUANTITIES)-1}")

        self.step_count += 1

        # Receive prior in-transit shipment at start of cycle (1-step supplier lead time)
        arrived = self.pending_order
        self.stock = min(int(MAX_CAPACITY), self.stock + arrived)

        # Dispatch new PO for next cycle
        order_qty = ACTION_QUANTITIES[int(action)]
        self.pending_order = order_qty

        # Stochastic customer demand with occasional surge events
        surge = 4.0 if self.np_random.random() < 0.12 else 0.0
        demand = int(self.np_random.poisson(self.base_demand + surge))
        fulfilled = min(self.stock, demand)
        stockouts = max(0, demand - self.stock)
        self.stock -= fulfilled
        self.demand_ema = 0.75 * self.demand_ema + 0.25 * float(demand)

        # Economic reward balancing service level vs holding & fixed ordering costs
        revenue = 2.2 * fulfilled
        holding_cost = 0.18 * self.stock
        order_cost = (3.5 + 0.25 * order_qty) if order_qty > 0 else 0.0
        stockout_penalty = 7.0 * stockouts
        safety_penalty = 2.0 if (self.stock < self.threshold and self.pending_order == 0) else 0.0

        reward = float(
            (revenue - holding_cost - order_cost - stockout_penalty - safety_penalty) / 10.0
        )

        terminated = False
        truncated = self.step_count >= self.max_steps
        info = {
            "demand": demand,
            "fulfilled": fulfilled,
            "stockouts": stockouts,
            "arrived": arrived,
            "ordered": order_qty,
            "stock_end": self.stock,
        }
        return self._get_obs(), reward, terminated, truncated, info
