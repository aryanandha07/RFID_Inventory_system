"""Integration tests for NEXUS Flask REST API, SQLite transactions, and AI endpoints."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nexus import create_app


class NexusApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_file = Path(self._tmpdir.name) / "test_inventory.db"
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": str(db_file),
                "SEED_DB": True,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_health_and_dashboard_render(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["database"], "connected")
        self.assertGreaterEqual(data["total_skus"], 6)

        html_res = self.client.get("/")
        self.assertEqual(html_res.status_code, 200)
        self.assertIn(b"Warehouse Digital Twin", html_res.data)

    def test_create_product_and_duplicate_conflict(self) -> None:
        payload = {
            "rfid_tag": "TAG999",
            "item_name": "Jetson Orin Nano",
            "category": "Edge AI",
            "stock_count": 15,
            "threshold": 5,
            "unit_cost": 249.0,
        }
        res = self.client.post("/api/products", json=payload)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["product"]["rfid_tag"], "TAG999")

        dup = self.client.post("/api/products", json=payload)
        self.assertEqual(dup.status_code, 409)

    def test_scan_atomic_zero_floor_and_unknown_tag(self) -> None:
        missing = self.client.post("/api/scan", json={"rfid_tag": "NO_SUCH_TAG", "action": "OUT"})
        self.assertEqual(missing.status_code, 404)

        res = self.client.post(
            "/api/scan",
            json={"rfid_tag": "TAG005", "action": "OUT", "quantity": 999, "source": "HARDWARE_RFID"},
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["product"]["stock_count"], 0)
        self.assertGreater(body["stockout_unfulfilled"], 0)
        self.assertIn("ai_recommendation", body)

    def test_ai_recommend_and_autopilot_execution(self) -> None:
        rec_res = self.client.get("/api/ai/recommend")
        self.assertEqual(rec_res.status_code, 200)
        rec_data = rec_res.get_json()
        self.assertGreaterEqual(rec_data["restocks_recommended"], 1)

        auto_res = self.client.post("/api/ai/autopilot", json={"rfid_tag": "TAG001"})
        self.assertEqual(auto_res.status_code, 200)
        auto_data = auto_res.get_json()
        self.assertEqual(auto_data["executed_count"], 1)
        self.assertGreater(auto_data["executed"][0]["new_stock"], 4)

    def test_simulate_burst_and_csv_export(self) -> None:
        sim = self.client.post("/api/simulate/burst", json={"events": 3})
        self.assertEqual(sim.status_code, 200)
        self.assertEqual(sim.get_json()["simulated_events"], 3)

        csv_res = self.client.get("/api/export.csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.content_type)
        self.assertIn(b"rfid_tag,item_name,category", csv_res.data)

    def test_threshold_update_and_api_key_guard(self) -> None:
        patch_res = self.client.patch("/api/products/TAG001/threshold", json={"threshold": 12})
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.get_json()["product"]["threshold"], 12)

        with tempfile.TemporaryDirectory() as secured_dir:
            secured_app = create_app(
                {
                    "TESTING": True,
                    "DATABASE_PATH": str(Path(secured_dir) / "sec.db"),
                    "API_KEY": "secret-token-123",
                    "SEED_DB": True,
                }
            )
            sec_client = secured_app.test_client()
            unauth = sec_client.post("/api/scan", json={"rfid_tag": "TAG001", "action": "OUT"})
            self.assertEqual(unauth.status_code, 401)
            auth = sec_client.post(
                "/api/scan",
                json={"rfid_tag": "TAG001", "action": "OUT"},
                headers={"X-API-Key": "secret-token-123"},
            )
            self.assertEqual(auth.status_code, 200)


if __name__ == "__main__":
    unittest.main()
