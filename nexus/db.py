"""SQLite persistence layer with WAL concurrency and atomic inventory transactions."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from nexus.config import BASE_DIR

SCHEMA_FILE = BASE_DIR / "schema.sql"

DEFAULT_SEED_PRODUCTS = [
    ("TAG001", "Arduino Uno R4 WiFi", "Microcontrollers", 4, 8, 5.2, 0, 27.50),
    ("TAG002", "MFRC522 UHF RFID Reader", "RF Sensors", 14, 10, 4.1, 0, 18.00),
    ("TAG003", "ESP32-S3 DevKitC", "IoT Modules", 22, 10, 6.0, 0, 12.40),
    ("TAG004", "Industrial Servo Nema-23", "Actuators", 6, 8, 3.8, 0, 64.00),
    ("TAG005", "LiFePO4 24V Battery Pack", "Power", 3, 6, 4.5, 0, 110.00),
    ("TAG006", "Raspberry Pi 5 (8GB)", "Edge Compute", 19, 8, 4.9, 0, 80.00),
]

DEFAULT_SEED_LOGS = [
    ("TAG001", "IN", 12, 12, "WEB_UI", "DOCK-A1", -42, "Initial warehouse intake"),
    ("TAG001", "OUT", 8, 4, "HARDWARE_RFID", "GATE-02", -51, "Assembly line dispatch"),
    ("TAG002", "IN", 18, 18, "WEB_UI", "DOCK-A1", -44, "Supplier shipment #402"),
    ("TAG002", "OUT", 4, 14, "SIMULATOR", "GATE-01", -49, "Field kit provisioning"),
    ("TAG003", "IN", 22, 22, "WEB_UI", "DOCK-A2", -40, "Batch stock intake"),
    ("TAG004", "OUT", 3, 6, "HARDWARE_RFID", "GATE-03", -55, "Robotics cell draw"),
    ("TAG005", "OUT", 5, 3, "SIMULATOR", "GATE-02", -58, "High-priority floor request"),
    ("TAG006", "IN", 19, 19, "WEB_UI", "DOCK-A1", -41, "Edge cluster stock"),
]


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection configured with Row factory, foreign keys, and WAL mode."""
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def ensure_initialized(db_path: str, seed: bool = True) -> None:
    """Create schema if missing and optionally populate realistic initial inventory."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    try:
        has_products_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='products'"
        ).fetchone()
        if not has_products_table:
            init_db(db_path, seed=seed)
    finally:
        conn.close()


def init_db(db_path: str, seed: bool = True) -> None:
    """Reset the database from schema.sql and optionally insert seed SKUs and logs."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = get_connection(db_path)
    try:
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        if seed:
            conn.executemany(
                """
                INSERT INTO products
                    (rfid_tag, item_name, category, stock_count, threshold, demand_ema, pending_order, unit_cost)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                DEFAULT_SEED_PRODUCTS,
            )
            conn.executemany(
                """
                INSERT INTO logs
                    (rfid_tag, action, delta, stock_after, source, gate_id, rssi, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                DEFAULT_SEED_LOGS,
            )
        conn.commit()
    finally:
        conn.close()


def list_products(db_path: str, search: str = "", status_filter: str = "all") -> list[dict[str, Any]]:
    """Fetch products ordered by criticality (stock vs threshold) and name."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, rfid_tag, item_name, category, stock_count, threshold,
                   demand_ema, pending_order, unit_cost, updated_at
            FROM products
            ORDER BY (CAST(stock_count AS REAL) / MAX(threshold, 1)) ASC, item_name ASC
            """
        ).fetchall()
    finally:
        conn.close()

    items: list[dict[str, Any]] = []
    q = search.strip().lower()
    for row in rows:
        item = dict(row)
        item["status"] = classify_status(item["stock_count"], item["threshold"])
        if q and q not in item["rfid_tag"].lower() and q not in item["item_name"].lower() and q not in item["category"].lower():
            continue
        if status_filter != "all" and item["status"].lower() != status_filter.lower():
            continue
        items.append(item)
    return items


def classify_status(stock_count: int, threshold: int) -> str:
    """Return inventory health tier: CRITICAL, LOW, or OPTIMAL."""
    if stock_count <= max(1, threshold // 2):
        return "CRITICAL"
    if stock_count <= threshold:
        return "LOW"
    return "OPTIMAL"


def create_product(
    db_path: str,
    rfid_tag: str,
    item_name: str,
    stock_count: int,
    threshold: int = 8,
    category: str = "General",
    unit_cost: float = 15.0,
) -> dict[str, Any]:
    """Insert a new RFID-tracked SKU and record its initial intake event if stock > 0."""
    tag = rfid_tag.strip().upper()
    name = item_name.strip()
    cat = category.strip() or "General"
    if not tag or not name:
        raise ValueError("RFID tag and item name are required.")
    if stock_count < 0 or threshold < 0 or unit_cost < 0:
        raise ValueError("Stock, threshold, and unit cost must be non-negative.")

    conn = get_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO products (rfid_tag, item_name, category, stock_count, threshold, unit_cost)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (tag, name, cat, stock_count, threshold, unit_cost),
            )
            if stock_count > 0:
                conn.execute(
                    """
                    INSERT INTO logs (rfid_tag, action, delta, stock_after, source, gate_id, rssi, notes)
                    VALUES (?, 'IN', ?, ?, 'WEB_UI', 'DOCK-A1', -42, 'Initial provisioning')
                    """,
                    (tag, stock_count, stock_count),
                )
            row = conn.execute("SELECT * FROM products WHERE rfid_tag = ?", (tag,)).fetchone()
        result = dict(row)
        result["status"] = classify_status(result["stock_count"], result["threshold"])
        return result
    finally:
        conn.close()


def update_threshold(db_path: str, rfid_tag: str, threshold: int) -> dict[str, Any]:
    """Update a SKU's reorder threshold atomically."""
    if threshold < 0:
        raise ValueError("Threshold must be non-negative.")
    tag = rfid_tag.strip().upper()
    conn = get_connection(db_path)
    try:
        with conn:
            cur = conn.execute(
                "UPDATE products SET threshold = ?, updated_at = CURRENT_TIMESTAMP WHERE rfid_tag = ?",
                (threshold, tag),
            )
            if cur.rowcount == 0:
                raise KeyError(f"RFID tag '{tag}' not found.")
            row = conn.execute("SELECT * FROM products WHERE rfid_tag = ?", (tag,)).fetchone()
        result = dict(row)
        result["status"] = classify_status(result["stock_count"], result["threshold"])
        return result
    finally:
        conn.close()


def record_scan(
    db_path: str,
    rfid_tag: str,
    action: str,
    quantity: int = 1,
    source: str = "WEB_UI",
    gate_id: str = "GATE-01",
    rssi: int = -48,
    notes: str = "",
) -> dict[str, Any]:
    """Atomically apply an inbound/outbound/AI-restock RFID event and persist an audit log."""
    tag = rfid_tag.strip().upper()
    act = action.strip().upper()
    if act not in {"IN", "OUT", "RESTOCK_AI"}:
        raise ValueError(f"Unsupported action '{action}'. Expected IN, OUT, or RESTOCK_AI.")
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")

    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM products WHERE rfid_tag = ?", (tag,)).fetchone()
        if row is None:
            conn.rollback()
            raise KeyError(f"RFID tag '{tag}' is not registered.")

        current_stock = int(row["stock_count"])
        current_ema = float(row["demand_ema"])

        if act == "OUT":
            actual_delta = min(current_stock, quantity)
            new_stock = current_stock - actual_delta
            new_ema = round(0.75 * current_ema + 0.25 * float(quantity), 2)
        else:
            actual_delta = quantity
            new_stock = current_stock + quantity
            new_ema = current_ema

        conn.execute(
            """
            UPDATE products
            SET stock_count = ?, demand_ema = ?, updated_at = CURRENT_TIMESTAMP
            WHERE rfid_tag = ?
            """,
            (new_stock, new_ema, tag),
        )
        cur = conn.execute(
            """
            INSERT INTO logs (rfid_tag, action, delta, stock_after, source, gate_id, rssi, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (tag, act, actual_delta, new_stock, source, gate_id, int(rssi), notes),
        )
        log_row = conn.execute("SELECT * FROM logs WHERE id = ?", (cur.lastrowid,)).fetchone()
        updated_row = conn.execute("SELECT * FROM products WHERE rfid_tag = ?", (tag,)).fetchone()
        conn.commit()

        product = dict(updated_row)
        product["status"] = classify_status(product["stock_count"], product["threshold"])
        return {
            "product": product,
            "log": dict(log_row),
            "fulfilled_delta": actual_delta,
            "stockout_unfulfilled": max(0, quantity - actual_delta) if act == "OUT" else 0,
        }
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


def list_logs(db_path: str, limit: int = 25, rfid_tag: str = "") -> list[dict[str, Any]]:
    """Return recent telemetry and audit logs."""
    conn = get_connection(db_path)
    try:
        if rfid_tag.strip():
            rows = conn.execute(
                "SELECT * FROM logs WHERE rfid_tag = ? ORDER BY id DESC LIMIT ?",
                (rfid_tag.strip().upper(), limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_logs(db_path: str) -> int:
    """Clear audit log records and return number of deleted rows."""
    conn = get_connection(db_path)
    try:
        with conn:
            cur = conn.execute("DELETE FROM logs")
            return cur.rowcount
    finally:
        conn.close()


def get_metrics_summary(db_path: str) -> dict[str, Any]:
    """Compute warehouse KPIs and chart series from live SQLite tables."""
    conn = get_connection(db_path)
    try:
        products = [dict(r) for r in conn.execute("SELECT * FROM products").fetchall()]
        action_rows = conn.execute(
            "SELECT action, COUNT(*) AS cnt, COALESCE(SUM(delta), 0) AS units FROM logs GROUP BY action"
        ).fetchall()
        source_rows = conn.execute(
            "SELECT source, COUNT(*) AS cnt FROM logs GROUP BY source"
        ).fetchall()
    finally:
        conn.close()

    total_skus = len(products)
    total_units = sum(int(p["stock_count"]) for p in products)
    total_value = round(sum(int(p["stock_count"]) * float(p["unit_cost"]) for p in products), 2)
    critical_count = sum(1 for p in products if classify_status(p["stock_count"], p["threshold"]) == "CRITICAL")
    low_count = sum(1 for p in products if classify_status(p["stock_count"], p["threshold"]) == "LOW")
    optimal_count = total_skus - critical_count - low_count
    service_health_pct = round((optimal_count / total_skus * 100.0), 1) if total_skus else 100.0

    counts_by_action = {r["action"]: {"events": int(r["cnt"]), "units": int(r["units"])} for r in action_rows}
    counts_by_source = {r["source"]: int(r["cnt"]) for r in source_rows}

    return {
        "total_skus": total_skus,
        "total_units": total_units,
        "inventory_value_usd": total_value,
        "critical_skus": critical_count,
        "low_skus": low_count,
        "optimal_skus": optimal_count,
        "service_health_pct": service_health_pct,
        "in_count": counts_by_action.get("IN", {}).get("events", 0),
        "out_count": counts_by_action.get("OUT", {}).get("events", 0),
        "ai_restock_count": counts_by_action.get("RESTOCK_AI", {}).get("events", 0),
        "actions": counts_by_action,
        "sources": counts_by_source,
    }
