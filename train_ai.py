from stable_baselines3 import DQN
from nexus_env import NexusInventoryEnv

print("--- [SYSTEM START] ---")
print("Initializing Environment...")
env = NexusInventoryEnv()

print("Constructing Neural Network (DQN)...")
# verbose=1 is the 'Secret Sauce' to see the logs!
model = DQN("MlpPolicy", env, verbose=1, learning_rate=1e-3)

print("Beginning AI Training Cycles (10,000 steps)...")
# Increased steps so you can actually see it working
model.learn(total_timesteps=10000)

print("Saving Trained Brain...")
model.save("nexus_ai_model")
print("--- [TRAINING COMPLETE] ---")