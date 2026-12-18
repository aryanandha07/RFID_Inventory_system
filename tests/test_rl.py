"""Unit tests for the Gymnasium inventory MDP and DQN inference wrapper."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
from stable_baselines3.common.env_checker import check_env

from nexus.rl.agent import NexusAIAgent
from nexus.rl.env import ACTION_QUANTITIES, NexusInventoryEnv, build_observation


class NexusRLTestCase(unittest.TestCase):
    def test_gymnasium_env_contract(self) -> None:
        env = NexusInventoryEnv(max_steps=20)
        check_env(env, warn=True)

        obs, info = env.reset(seed=42)
        self.assertEqual(obs.shape, (5,))
        self.assertTrue(np.all(obs >= 0.0) and np.all(obs <= 1.0))
        self.assertIn("threshold", info)

        for _ in range(20):
            obs, reward, terminated, truncated, _step_info = env.step(0)
            self.assertEqual(obs.shape, (5,))
            self.assertIsInstance(reward, float)
            self.assertFalse(terminated)
        self.assertTrue(truncated)

    def test_observation_bounds_under_extreme_inputs(self) -> None:
        obs = build_observation(stock_count=9999, threshold=0, demand_ema=500, pending_order=200)
        self.assertEqual(obs.dtype, np.float32)
        self.assertTrue(np.all(obs >= 0.0) and np.all(obs <= 1.0))

    def test_agent_fallback_and_q_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            agent = NexusAIAgent(model_path=str(Path(tmpdir) / "missing_model.zip"))
            self.assertFalse(agent.model_loaded)

            rec = agent.recommend_sku(
                {"rfid_tag": "TAG001", "item_name": "Sensor", "stock_count": 2, "threshold": 10, "demand_ema": 5.0}
            )
            self.assertIn(rec["recommended_qty"], ACTION_QUANTITIES.values())
            self.assertGreater(rec["recommended_qty"], 0)
            self.assertEqual(len(rec["q_values"]), 4)

    def test_loaded_dqn_checkpoint_inference(self) -> None:
        model_path = Path(__file__).resolve().parent.parent / "nexus_ai_model.zip"
        if not model_path.exists():
            self.skipTest("Trained model checkpoint not present")
        agent = NexusAIAgent(model_path=str(model_path))
        self.assertTrue(agent.model_loaded)
        rec = agent.recommend_sku(
            {"rfid_tag": "TAG001", "item_name": "Arduino", "stock_count": 1, "threshold": 10, "demand_ema": 6.0}
        )
        self.assertEqual(rec["inference_mode"], "dqn_neural_policy")
        self.assertGreater(rec["recommended_qty"], 0)
        self.assertEqual(len(rec["q_values"]), 4)


if __name__ == "__main__":
    unittest.main()
