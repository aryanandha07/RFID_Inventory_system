"""Train the NEXUS DQN replenishment policy and benchmark against classic baselines."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
from stable_baselines3 import DQN
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.env_checker import check_env

from nexus.config import BASE_DIR
from nexus.rl.env import ACTION_QUANTITIES, NexusInventoryEnv


class RewardHistoryCallback(BaseCallback):
    """Records episode rewards during SB3 training for learning curve visualization."""

    def __init__(self) -> None:
        super().__init__()
        self.episode_rewards: list[float] = []
        self._current_reward: float = 0.0

    def _on_step(self) -> bool:
        reward = float(self.locals["rewards"][0])
        done = bool(self.locals["dones"][0])
        self._current_reward += reward
        if done:
            self.episode_rewards.append(self._current_reward)
            self._current_reward = 0.0
        return True


def evaluate_policy(
    policy_fn: Callable[[np.ndarray, dict], int],
    episodes: int = 50,
    seed_start: int = 1000,
) -> dict[str, float]:
    """Evaluate any policy over deterministic episode seeds and return operational KPIs."""
    env = NexusInventoryEnv()
    rewards: list[float] = []
    stockout_steps = 0
    total_steps = 0
    demand_total = 0
    fulfilled_total = 0
    stock_levels: list[int] = []
    orders_placed = 0

    for ep in range(episodes):
        obs, info = env.reset(seed=seed_start + ep)
        ep_reward = 0.0
        done = False
        while not done:
            state_ctx = {
                "stock": env.stock,
                "threshold": env.threshold,
                "pending_order": env.pending_order,
                "demand_ema": env.demand_ema,
            }
            action = int(policy_fn(obs, state_ctx))
            if ACTION_QUANTITIES[action] > 0:
                orders_placed += 1
            obs, reward, terminated, truncated, step_info = env.step(action)
            ep_reward += reward
            total_steps += 1
            demand_total += step_info["demand"]
            fulfilled_total += step_info["fulfilled"]
            stock_levels.append(step_info["stock_end"])
            if step_info["stockouts"] > 0:
                stockout_steps += 1
            done = terminated or truncated
        rewards.append(ep_reward)

    fill_rate = (fulfilled_total / demand_total * 100.0) if demand_total else 100.0
    stockout_rate = (stockout_steps / total_steps * 100.0) if total_steps else 0.0
    return {
        "episodes": episodes,
        "mean_reward": round(float(np.mean(rewards)), 2),
        "std_reward": round(float(np.std(rewards)), 2),
        "fill_rate_pct": round(float(fill_rate), 2),
        "stockout_rate_pct": round(float(stockout_rate), 2),
        "avg_ending_stock": round(float(np.mean(stock_levels)), 2),
        "orders_per_episode": round(orders_placed / episodes, 2),
    }


def _reorder_point_policy(_obs: np.ndarray, ctx: dict) -> int:
    """Classical (s, Q) heuristic: order +15 when on-hand stock <= threshold."""
    if ctx["stock"] <= ctx["threshold"] and ctx["pending_order"] == 0:
        return 2
    return 0


def _generate_benchmark_chart(
    episode_rewards: list[float],
    results: dict[str, dict[str, float]],
    output_path: Path,
) -> None:
    """Create a dark-themed two-panel figure showing learning curve and policy comparison."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.style.use("dark_background")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), dpi=160)
    fig.patch.set_facecolor("#0b0f1a")
    for ax in axes:
        ax.set_facecolor("#111827")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#334155")
        ax.spines["bottom"].set_color("#334155")
        ax.grid(color="#1e293b", linestyle="--", linewidth=0.7, alpha=0.7)

    # Panel 1: DQN Training Reward Curve
    ax1 = axes[0]
    ep_x = np.arange(1, len(episode_rewards) + 1)
    ax1.plot(ep_x, episode_rewards, color="#6366f1", alpha=0.35, linewidth=1.0, label="Episode Reward")
    if len(episode_rewards) >= 10:
        window = min(25, len(episode_rewards))
        rolling = np.convolve(episode_rewards, np.ones(window) / window, mode="valid")
        ax1.plot(
            np.arange(window, len(episode_rewards) + 1),
            rolling,
            color="#10b981",
            linewidth=2.3,
            label=f"{window}-Ep Moving Avg",
        )
    ax1.set_title("DQN Training Convergence", fontsize=12, fontweight="bold", color="#f8fafc", pad=10)
    ax1.set_xlabel("Training Episode (90 cycles/ep)", color="#94a3b8")
    ax1.set_ylabel("Cumulative Episode Reward", color="#94a3b8")
    ax1.legend(frameon=False, fontsize=9)

    # Panel 2: Policy Comparison (Mean Reward & Fill Rate)
    ax2 = axes[1]
    labels = ["Random", "Heuristic (s, Q)", "NEXUS DQN"]
    keys = ["random", "heuristic_sq", "dqn"]
    means = [results[k]["mean_reward"] for k in keys]
    colors = ["#ef4444", "#f59e0b", "#10b981"]

    bars = ax2.bar(labels, means, color=colors, width=0.52, edgecolor="#1e293b", linewidth=1.0)
    ax2.axhline(0, color="#475569", linewidth=0.9)
    ax2.set_ylim(min(means) - 24, max(means) + 20)
    ax2.set_title("50-Episode Evaluation: Mean Reward", fontsize=12, fontweight="bold", color="#f8fafc", pad=12)
    ax2.set_ylabel("Mean Episode Reward (Higher = Better)", color="#94a3b8")

    for bar, k in zip(bars, keys):
        val = bar.get_height()
        fill = results[k]["fill_rate_pct"]
        y_pos = val + 2.5 if val >= 0 else val - 2.5
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            y_pos,
            f"{val:+.1f}\n({fill:.1f}% fill)",
            ha="center",
            va="bottom" if val >= 0 else "top",
            fontsize=8.5,
            fontweight="bold",
            color="#f1f5f9",
        )

    plt.tight_layout(pad=1.8)
    fig.savefig(output_path, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)


def train_and_benchmark(
    total_timesteps: int = 25000,
    model_output: Path | None = None,
    benchmark_output: Path | None = None,
    chart_output: Path | None = None,
) -> dict:
    """Validate MDP, train DQN agent, benchmark baselines, and persist artifacts."""
    model_path = model_output or (BASE_DIR / "nexus_ai_model.zip")
    bench_path = benchmark_output or (BASE_DIR / "docs" / "benchmark_results.json")
    plot_path = chart_output or (BASE_DIR / "docs" / "images" / "rl_benchmark.png")

    env = NexusInventoryEnv()
    check_env(env, warn=True)
    print("[RL] Environment validated via Gymnasium check_env.", flush=True)

    callback = RewardHistoryCallback()
    model = DQN(
        "MlpPolicy",
        env,
        learning_rate=7e-4,
        buffer_size=20000,
        learning_starts=800,
        batch_size=64,
        train_freq=8,
        gradient_steps=2,
        gamma=0.98,
        exploration_fraction=0.35,
        exploration_final_eps=0.04,
        target_update_interval=500,
        policy_kwargs={"net_arch": [64, 64]},
        seed=42,
        verbose=0,
    )
    print(f"[RL] Training DQN for {total_timesteps} timesteps...", flush=True)
    model.learn(total_timesteps=total_timesteps, callback=callback)
    model.save(str(model_path.with_suffix("")))
    print(f"[RL] Model saved to {model_path}. Evaluating 50 episodes per policy...", flush=True)

    rng = np.random.default_rng(123)
    random_stats = evaluate_policy(lambda _obs, _ctx: int(rng.integers(0, 4)), episodes=50)
    heuristic_stats = evaluate_policy(_reorder_point_policy, episodes=50)
    dqn_stats = evaluate_policy(
        lambda obs, _ctx: int(model.predict(obs, deterministic=True)[0]),
        episodes=50,
    )

    results = {
        "total_timesteps": total_timesteps,
        "episodes_trained": len(callback.episode_rewards),
        "policies": {
            "random": random_stats,
            "heuristic_sq": heuristic_stats,
            "dqn": dqn_stats,
        },
    }

    bench_path.parent.mkdir(parents=True, exist_ok=True)
    bench_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    _generate_benchmark_chart(callback.episode_rewards, results["policies"], plot_path)
    return results


if __name__ == "__main__":
    summary = train_and_benchmark()
    print(json.dumps(summary, indent=2))
