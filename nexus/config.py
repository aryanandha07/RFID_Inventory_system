"""Application configuration for the NEXUS RFID Inventory System."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    """Immutable runtime settings populated from environment variables."""

    SECRET_KEY: str = os.environ.get("NEXUS_SECRET_KEY", "dev-nexus-change-in-production")
    DATABASE_PATH: str = os.environ.get("NEXUS_DB_PATH", str(BASE_DIR / "inventory.db"))
    MODEL_PATH: str = os.environ.get("NEXUS_MODEL_PATH", str(BASE_DIR / "nexus_ai_model.zip"))
    BENCHMARK_PATH: str = os.environ.get(
        "NEXUS_BENCHMARK_PATH", str(BASE_DIR / "docs" / "benchmark_results.json")
    )
    API_KEY: str = os.environ.get("NEXUS_API_KEY", "")
    DEBUG: bool = os.environ.get("NEXUS_DEBUG", "false").lower() in {"1", "true", "yes"}
