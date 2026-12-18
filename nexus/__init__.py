"""NEXUS Autonomous RFID Logistics Ecosystem application factory."""

from __future__ import annotations

from typing import Any

from flask import Flask

from nexus.config import Config
from nexus.db import ensure_initialized
from nexus.rl.agent import NexusAIAgent
from nexus.routes import bp


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Construct and configure the Flask application instance."""
    cfg = Config()
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config["SECRET_KEY"] = cfg.SECRET_KEY
    app.config["DATABASE_PATH"] = cfg.DATABASE_PATH
    app.config["MODEL_PATH"] = cfg.MODEL_PATH
    app.config["BENCHMARK_PATH"] = cfg.BENCHMARK_PATH
    app.config["API_KEY"] = cfg.API_KEY
    app.config["DEBUG"] = cfg.DEBUG
    app.json.sort_keys = False

    if test_config:
        app.config.update(test_config)

    seed_db = app.config.get("SEED_DB", True)
    ensure_initialized(app.config["DATABASE_PATH"], seed=seed_db)

    app.extensions["nexus_ai"] = NexusAIAgent(
        model_path=app.config["MODEL_PATH"],
        benchmark_path=app.config.get("BENCHMARK_PATH"),
    )
    app.register_blueprint(bp)
    return app
