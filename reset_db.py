"""Initialize or reset the NEXUS SQLite database (alias for database.py)."""

from nexus.config import Config
from nexus.db import init_db

if __name__ == "__main__":
    cfg = Config()
    init_db(cfg.DATABASE_PATH, seed=True)
    print(f"Database reset and seeded at {cfg.DATABASE_PATH}")
