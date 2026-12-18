"""Web UI and JSON REST API routes for NEXUS."""

from __future__ import annotations

import csv
import io
import random
import sqlite3
from functools import wraps
from typing import Callable

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from nexus.config import BASE_DIR

from nexus.db import (
    clear_logs,
    create_product,
    get_metrics_summary,
    list_logs,
    list_products,
    record_scan,
    update_threshold,
)

bp = Blueprint("nexus", __name__)


def _require_api_key_if_configured(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        configured_key = current_app.config.get("API_KEY", "")
        if configured_key:
            provided = request.headers.get("X-API-Key", "")
            if provided != configured_key:
                return jsonify({"error": "Unauthorized: invalid or missing X-API-Key"}), 401
        return fn(*args, **kwargs)

    return wrapper


def _db_path() -> str:
    return current_app.config["DATABASE_PATH"]


def _ai_agent():
    return current_app.extensions["nexus_ai"]


@bp.route("/")
def index():
    db_path = _db_path()
    ai = _ai_agent()
    products = list_products(db_path)
    logs = list_logs(db_path, limit=15)
    metrics = get_metrics_summary(db_path)
    portfolio = ai.recommend_portfolio(db_path)
    benchmarks = ai.get_benchmarks()
    return render_template(
        "index.html",
        products=products,
        logs=logs,
        metrics=metrics,
        portfolio=portfolio,
        benchmarks=benchmarks,
    )


@bp.route("/docs/images/<path:filename>")
def docs_image(filename: str):
    return send_from_directory(BASE_DIR / "docs" / "images", filename)


@bp.route("/api/health", methods=["GET"])
def api_health():
    ai = _ai_agent()
    metrics = get_metrics_summary(_db_path())
    return jsonify(
        {
            "status": "ok",
            "database": "connected",
            "total_skus": metrics["total_skus"],
            "ai_model_loaded": ai.model_loaded,
        }
    )


@bp.route("/api/inventory", methods=["GET"])
def api_inventory():
    search = request.args.get("q", "")
    status_filter = request.args.get("status", "all")
    db_path = _db_path()
    return jsonify(
        {
            "products": list_products(db_path, search=search, status_filter=status_filter),
            "metrics": get_metrics_summary(db_path),
        }
    )


@bp.route("/api/products", methods=["POST"])
@_require_api_key_if_configured
def api_create_product():
    payload = request.get_json(silent=True) or request.form
    tag = str(payload.get("rfid_tag", "")).strip().upper()
    name = str(payload.get("item_name", "")).strip()
    category = str(payload.get("category", "General")).strip() or "General"

    try:
        stock = int(payload.get("stock_count", 0))
        threshold = int(payload.get("threshold", 8))
        unit_cost = float(payload.get("unit_cost", 15.0))
    except (TypeError, ValueError):
        return jsonify({"error": "stock_count, threshold, and unit_cost must be numeric."}), 400

    try:
        created = create_product(
            _db_path(),
            rfid_tag=tag,
            item_name=name,
            stock_count=stock,
            threshold=threshold,
            category=category,
            unit_cost=unit_cost,
        )
        return jsonify({"product": created}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except sqlite3.IntegrityError:
        return jsonify({"error": f"RFID tag '{tag}' already exists."}), 409


@bp.route("/api/products/<tag_id>/threshold", methods=["PATCH"])
@_require_api_key_if_configured
def api_update_threshold(tag_id: str):
    payload = request.get_json(silent=True) or {}
    try:
        threshold = int(payload["threshold"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Valid integer 'threshold' is required."}), 400

    try:
        updated = update_threshold(_db_path(), tag_id, threshold)
        return jsonify({"product": updated})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except KeyError as exc:
        return jsonify({"error": str(exc)}), 404


@bp.route("/api/scan", methods=["POST"])
@_require_api_key_if_configured
def api_scan():
    payload = request.get_json(silent=True) or {}
    tag = str(payload.get("rfid_tag", "")).strip().upper()
    action = str(payload.get("action", "OUT")).strip().upper()
    source = str(payload.get("source", "HARDWARE_RFID")).strip().upper()
    gate_id = str(payload.get("gate_id", "GATE-01")).strip().upper()
    notes = str(payload.get("notes", "")).strip()

    if not tag:
        return jsonify({"error": "rfid_tag is required."}), 400

    try:
        quantity = int(payload.get("quantity", 1))
        rssi = int(payload.get("rssi", -48))
    except (TypeError, ValueError):
        return jsonify({"error": "quantity and rssi must be integers."}), 400

    try:
        result = record_scan(
            _db_path(),
            rfid_tag=tag,
            action=action,
            quantity=quantity,
            source=source,
            gate_id=gate_id,
            rssi=rssi,
            notes=notes,
        )
        recommendation = _ai_agent().recommend_sku(result["product"])
        result["ai_recommendation"] = recommendation
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except KeyError as exc:
        return jsonify({"error": str(exc)}), 404


@bp.route("/api/simulate/burst", methods=["POST"])
def api_simulate_burst():
    """Simulate a realistic burst of RFID warehouse scans for live demos."""
    payload = request.get_json(silent=True) or {}
    events_count = min(max(int(payload.get("events", 5)), 1), 15)
    db_path = _db_path()
    products = list_products(db_path)
    if not products:
        return jsonify({"error": "No SKUs available to simulate."}), 400

    events = []
    gates = ["GATE-01", "GATE-02", "GATE-03", "DOCK-A1"]
    for _ in range(events_count):
        sku = random.choice(products)
        action = "OUT" if random.random() < 0.78 else "IN"
        qty = random.randint(1, 3)
        res = record_scan(
            db_path=db_path,
            rfid_tag=sku["rfid_tag"],
            action=action,
            quantity=qty,
            source="SIMULATOR",
            gate_id=random.choice(gates),
            rssi=random.randint(-62, -38),
            notes="Simulated telemetry burst",
        )
        events.append(res["log"])

    return jsonify({"simulated_events": len(events), "events": events})


@bp.route("/api/ai/recommend", methods=["GET"])
def api_ai_recommend():
    ai = _ai_agent()
    portfolio = ai.recommend_portfolio(_db_path())
    portfolio["benchmarks"] = ai.get_benchmarks()
    return jsonify(portfolio)


@bp.route("/api/ai/autopilot", methods=["POST"])
@_require_api_key_if_configured
def api_ai_autopilot():
    payload = request.get_json(silent=True) or {}
    rfid_tag = payload.get("rfid_tag")
    try:
        result = _ai_agent().run_autopilot(_db_path(), rfid_tag=rfid_tag)
        return jsonify(result)
    except KeyError as exc:
        return jsonify({"error": str(exc)}), 404


@bp.route("/api/logs", methods=["GET"])
def api_get_logs():
    limit = min(max(request.args.get("limit", default=25, type=int), 1), 200)
    tag = request.args.get("tag", "")
    return jsonify({"logs": list_logs(_db_path(), limit=limit, rfid_tag=tag)})


@bp.route("/api/logs", methods=["DELETE"])
@_require_api_key_if_configured
def api_clear_logs():
    deleted = clear_logs(_db_path())
    return jsonify({"deleted": deleted})


@bp.route("/api/export.csv", methods=["GET"])
def api_export_csv():
    products = list_products(_db_path())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["rfid_tag", "item_name", "category", "stock_count", "threshold", "status", "demand_ema", "unit_cost", "updated_at"]
    )
    for p in products:
        writer.writerow(
            [
                p["rfid_tag"],
                p["item_name"],
                p["category"],
                p["stock_count"],
                p["threshold"],
                p["status"],
                p["demand_ema"],
                p["unit_cost"],
                p["updated_at"],
            ]
        )
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=nexus_inventory_snapshot.csv"},
    )


# --- Legacy form/link compatibility routes ---


@bp.route("/add_product", methods=["POST"])
def legacy_add_product():
    tag = request.form.get("rfid_tag", "").strip().upper()
    name = request.form.get("item_name", "").strip()
    category = request.form.get("category", "General").strip() or "General"
    try:
        stock = int(request.form.get("stock_count", 0))
        threshold = int(request.form.get("threshold", 8))
    except ValueError:
        flash("Invalid quantity or threshold: must be an integer.", "danger")
        return redirect(url_for("nexus.index"))

    try:
        create_product(_db_path(), tag, name, stock, threshold=threshold, category=category)
        flash(f"Provisioned {name} [{tag}] with {stock} units.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    except sqlite3.IntegrityError:
        flash(f"Duplicate tag: {tag} already exists.", "danger")
    return redirect(url_for("nexus.index"))


@bp.route("/scan/<tag_id>/<action>")
def legacy_scan_sim(tag_id: str, action: str):
    try:
        record_scan(_db_path(), rfid_tag=tag_id, action=action, quantity=1, source="WEB_UI")
    except (ValueError, KeyError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("nexus.index"))


@bp.route("/clear_logs")
def legacy_clear_logs():
    clear_logs(_db_path())
    flash("System audit logs cleared.", "success")
    return redirect(url_for("nexus.index"))
