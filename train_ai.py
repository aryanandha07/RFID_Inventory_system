"""CLI entrypoint to train the NEXUS DQN model and export benchmark results."""

import json

from nexus.rl.train import train_and_benchmark

if __name__ == "__main__":
    print("--- [NEXUS RL TRAINING START] ---", flush=True)
    results = train_and_benchmark(total_timesteps=25000)
    print(json.dumps(results, indent=2))
    print("--- [TRAINING & BENCHMARK COMPLETE] ---")
