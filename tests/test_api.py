"""API integration tests; run with `python -m unittest discover -s tests -v`."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import app.database as database
import app.main as main_module
from app.main import app


class ServeXApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        database.DATABASE_PATH = Path(cls.temp_dir.name) / "test-servex.db"
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        cls.temp_dir.cleanup()

    def setUp(self):
        # Each test gets a clean database while reusing the test app instance.
        with database.connection() as conn:
            conn.execute("DELETE FROM order_items")
            conn.execute("DELETE FROM orders")
        from app.main import seed_demo_data
        seed_demo_data()

    def admin_headers(self):
        return {"X-ServeX-Admin-Key": "dev-servex-key-change-me"}

    def test_health_and_menu_seed(self):
        health = self.client.get("/api/v1/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")
        menu = self.client.get("/api/v1/menu")
        self.assertEqual(menu.status_code, 200)
        self.assertEqual(len(menu.json()["items"]), 35)
        self.assertIn("Chinese", menu.json()["categories"])
        self.assertIn("Indian Mains", menu.json()["categories"])

    def test_table_qr_generation(self):
        response = self.client.get("/api/v1/qr?table=T11")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("content-type"), "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG\r\n\x1a\n"))
        link = self.client.get("/api/v1/qr-link?table=T11")
        self.assertEqual(link.status_code, 200)
        self.assertIn("table=T11", link.json()["url"])
        invalid = self.client.get("/api/v1/qr?table=T%2F1")
        self.assertEqual(invalid.status_code, 422)

    def test_order_creation_calculates_prices_on_server(self):
        response = self.client.post("/api/v1/orders", json={
            "customer_name": "Test Guest", "table_number": "T08",
            "items": [{"item_id": "veg-fried-rice", "quantity": 2}, {"item_id": "chilli-paneer", "quantity": 1}],
        })
        self.assertEqual(response.status_code, 201, response.text)
        order = response.json()
        self.assertEqual(order["subtotal"], 587.0)
        self.assertEqual(order["total"], 587.0)
        self.assertEqual(order["status"], "placed")
        self.assertEqual(len(order["items"]), 2)
        self.assertEqual(self.client.get(f"/api/v1/orders/{order['id']}").status_code, 200)

    def test_configured_tax_is_included_in_server_and_menu_totals(self):
        original_rate = main_module.TAX_RATE
        main_module.TAX_RATE = 0.05
        try:
            menu = self.client.get("/api/v1/menu")
            self.assertEqual(menu.json()["tax_rate"], 0.05)
            response = self.client.post("/api/v1/orders", json={
                "customer_name": "Tax Guest", "table_number": "T10",
                "items": [{"item_id": "veg-fried-rice", "quantity": 1}],
            })
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json()["subtotal"], 179.0)
            self.assertEqual(response.json()["tax"], 8.95)
            self.assertEqual(response.json()["total"], 187.95)
        finally:
            main_module.TAX_RATE = original_rate

    def test_rejects_blank_name_and_invalid_table_number(self):
        payload = {"customer_name": "  ", "table_number": "T01", "items": [{"item_id": "dal-tadka", "quantity": 1}]}
        self.assertEqual(self.client.post("/api/v1/orders", json=payload).status_code, 422)
        payload["customer_name"] = "Guest"
        payload["table_number"] = "T/01"
        self.assertEqual(self.client.post("/api/v1/orders", json=payload).status_code, 422)

    def test_rejects_unavailable_or_unknown_item(self):
        response = self.client.post("/api/v1/orders", json={
            "customer_name": "Test Guest", "table_number": "T02",
            "items": [{"item_id": "not-on-menu", "quantity": 1}],
        })
        self.assertEqual(response.status_code, 422)

    def test_idempotency_returns_same_order(self):
        payload = {"customer_name": "Retry Guest", "table_number": "T03", "items": [{"item_id": "dal-tadka", "quantity": 1}]}
        headers = {"Idempotency-Key": "retry-key-123456"}
        first = self.client.post("/api/v1/orders", json=payload, headers=headers)
        second = self.client.post("/api/v1/orders", json=payload, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(first.json()["id"], second.json()["id"])

    def test_admin_requires_key(self):
        self.assertEqual(self.client.get("/api/v1/admin/orders").status_code, 401)
        response = self.client.get("/api/v1/admin/orders", headers=self.admin_headers())
        self.assertEqual(response.status_code, 200)

    def test_status_lifecycle_and_invalid_transition(self):
        placed = self.client.post("/api/v1/orders", json={
            "customer_name": "Lifecycle Guest", "table_number": "T04",
            "items": [{"item_id": "butter-naan", "quantity": 2}],
        }).json()
        order_id = placed["id"]
        bad = self.client.patch(f"/api/v1/admin/orders/{order_id}/status", headers=self.admin_headers(), json={"status": "ready"})
        self.assertEqual(bad.status_code, 409)
        for status in ("accepted", "preparing", "ready", "served"):
            response = self.client.patch(f"/api/v1/admin/orders/{order_id}/status", headers=self.admin_headers(), json={"status": status})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["status"], status)
        terminal = self.client.patch(f"/api/v1/admin/orders/{order_id}/status", headers=self.admin_headers(), json={"status": "preparing"})
        self.assertEqual(terminal.status_code, 409)

    def test_summary_reflects_order_and_menu(self):
        self.client.post("/api/v1/orders", json={
            "customer_name": "Summary Guest", "table_number": "T05",
            "items": [{"item_id": "sweet-lassi", "quantity": 1}],
        })
        summary = self.client.get("/api/v1/admin/summary", headers=self.admin_headers())
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()["available_menu_items"], 35)
        self.assertGreaterEqual(summary.json()["today_orders"], 1)


if __name__ == "__main__":
    unittest.main()
