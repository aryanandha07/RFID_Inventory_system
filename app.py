"""Entrypoint for running the NEXUS RFID Inventory & AI Command Center."""

import os

from nexus import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=app.config["DEBUG"])
