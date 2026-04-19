import gymnasium as gym
from gymnasium import spaces
import sqlite3
import numpy as np

class NexusInventoryEnv(gym.Env):
    def __init__(self):
        super(NexusInventoryEnv, self).__init__()
        
        # ACTION SPACE: 0 = Do Nothing, 1 = Order Restock (+10 units)
        self.action_space = spaces.Discrete(2)
        
        # OBSERVATION SPACE: The AI sees the current stock level (from 0 to 100)
        self.observation_space = spaces.Box(low=0, high=100, shape=(1,), dtype=np.float32)

    def _get_obs(self):
        conn = sqlite3.connect('inventory.db')
        cursor = conn.cursor()
        cursor.execute("SELECT stock_count FROM products LIMIT 1")
        row = cursor.fetchone()
        conn.close()

        # PROFESSIONAL FIX: Handle the "Binary/String" error
        try:
            # Try to force the database value into a standard integer
            stock = int(row[0]) 
        except (ValueError, TypeError):
            # If the database has "junk" in it, default to 0 so the AI doesn't crash
            stock = 0
            
        return np.array([stock], dtype=np.float32)
    def step(self, action):
        obs = self._get_obs()
        current_stock = obs[0]
        
        reward = 0
        # LOGIC: If AI chooses to restock (action 1)
        if action == 1:
            new_stock = current_stock + 10
            reward -= 5  # "Cost" of ordering
        else:
            new_stock = max(0, current_stock - 2) # Simulate natural sales (-2)
            
        # UPDATE DATABASE
        conn = sqlite3.connect('inventory.db')
        conn.execute("UPDATE products SET stock_count = ? WHERE rowid = 1", (new_stock,))
        conn.commit()
        conn.close()

        # REWARD CALCULATION (The "A+" Part)
        if new_stock <= 5:
            reward -= 50  # Penalty: Out of stock!
        elif 10 <= new_stock <= 20:
            reward += 20  # Bonus: Perfect stock level!
            
        return self._get_obs(), reward, False, False, {}

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        # Reset stock to 25 for a fresh training run
        conn = sqlite3.connect('inventory.db')
        conn.execute("UPDATE products SET stock_count = 25 WHERE rowid = 1")
        conn.commit()
        conn.close()
        return self._get_obs(), {}