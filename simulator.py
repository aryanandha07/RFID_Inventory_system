"""RFID hardware simulator and serial-to-REST telemetry bridge for NEXUS."""

from __future__ import annotations

import argparse
import random
import time

import requests

DEFAULT_URL = "http://127.0.0.1:5000"
DEFAULT_TAGS = ["TAG001", "TAG002", "TAG003", "TAG004", "TAG005", "TAG006"]
GATES = ["GATE-01", "GATE-02", "GATE-03", "DOCK-A1"]


def send_scan(
    base_url: str,
    rfid_tag: str,
    action: str = "OUT",
    quantity: int = 1,
    gate_id: str = "GATE-01",
    source: str = "SIMULATOR",
    api_key: str = "",
) -> dict:
    """Transmit a structured RFID telemetry payload to the NEXUS ingestion API."""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key

    payload = {
        "rfid_tag": rfid_tag.strip().upper(),
        "action": action.strip().upper(),
        "quantity": quantity,
        "source": source,
        "gate_id": gate_id,
        "rssi": random.randint(-64, -38),
        "notes": "RFID reader telemetry frame",
    }
    resp = requests.post(f"{base_url.rstrip('/')}/api/scan", json=payload, headers=headers, timeout=5)
    resp.raise_for_status()
    return resp.json()


def run_burst(base_url: str, events: int, delay: float, api_key: str) -> None:
    """Emit a synthetic stream of warehouse RFID gate scans."""
    print(f"[NEXUS SIMULATOR] Streaming {events} RFID events to {base_url}...")
    for idx in range(events):
        tag = random.choice(DEFAULT_TAGS)
        action = "OUT" if random.random() < 0.78 else "IN"
        qty = random.randint(1, 3)
        gate = random.choice(GATES)
        try:
            res = send_scan(base_url, tag, action=action, quantity=qty, gate_id=gate, api_key=api_key)
            prod = res["product"]
            ai = res["ai_recommendation"]
            print(
                f"  [{idx + 1}/{events}] {gate} | {tag} {action} x{qty} -> "
                f"stock={prod['stock_count']} ({prod['status']}) | AI={ai['action_label']}"
            )
        except requests.RequestException as exc:
            print(f"  [{idx + 1}/{events}] ERROR communicating with NEXUS API: {exc}")
        time.sleep(delay)


def run_interactive(base_url: str, api_key: str) -> None:
    """Interactive operator console for manual tag scans."""
    print("--- NEXUS VIRTUAL RFID GATE CONSOLE ---")
    print(f"Sample Tags: {', '.join(DEFAULT_TAGS)}")
    print("Format: <TAG> [IN|OUT] [QTY]  (e.g. 'TAG001 OUT 2') | Type 'EXIT' to quit.")
    while True:
        raw = input("\nScan > ").strip()
        if not raw:
            continue
        if raw.upper() == "EXIT":
            break
        parts = raw.split()
        tag = parts[0].upper()
        action = parts[1].upper() if len(parts) > 1 else "OUT"
        qty = int(parts[2]) if len(parts) > 2 else 1
        try:
            res = send_scan(base_url, tag, action=action, quantity=qty, api_key=api_key)
            print(
                f"OK: {tag} -> stock={res['product']['stock_count']} "
                f"| AI advice: {res['ai_recommendation']['action_label']}"
            )
        except Exception as exc:
            print(f"ERROR: {exc}")


def run_serial_bridge(base_url: str, port: str, baud: int, api_key: str) -> None:
    """Bridge real Arduino/MFRC522 serial output (lines like 'TAG001,OUT') to NEXUS."""
    try:
        import serial  # type: ignore
    except ImportError:
        print("pyserial is not installed. Run `pip install pyserial` to enable hardware serial mode.")
        return

    print(f"[SERIAL BRIDGE] Listening on {port} @ {baud} baud...")
    with serial.Serial(port, baud, timeout=1) as ser:
        while True:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(",")]
            tag = parts[0].upper()
            action = parts[1].upper() if len(parts) > 1 else "OUT"
            try:
                res = send_scan(
                    base_url, tag, action=action, source="HARDWARE_RFID", gate_id=port, api_key=api_key
                )
                print(f"[HW] {tag} {action} -> stock={res['product']['stock_count']}")
            except Exception as exc:
                print(f"[HW ERROR] {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="NEXUS RFID Hardware & Telemetry Simulator")
    parser.add_argument("--url", default=DEFAULT_URL, help="NEXUS server base URL")
    parser.add_argument("--mode", choices=["burst", "interactive", "serial"], default="burst")
    parser.add_argument("--events", type=int, default=10, help="Number of events in burst mode")
    parser.add_argument("--delay", type=float, default=0.35, help="Seconds between burst events")
    parser.add_argument("--port", default="COM3", help="Serial port for hardware mode")
    parser.add_argument("--baud", type=int, default=9600, help="Serial baud rate")
    parser.add_argument("--api-key", default="", help="Optional X-API-Key header")
    args = parser.parse_args()

    if args.mode == "burst":
        run_burst(args.url, args.events, args.delay, args.api_key)
    elif args.mode == "interactive":
        run_interactive(args.url, args.api_key)
    else:
        run_serial_bridge(args.url, args.port, args.baud, args.api_key)


if __name__ == "__main__":
    main()
