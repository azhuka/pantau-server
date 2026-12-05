"""Automated integration & API contract test suite for Pantau Server."""

import unittest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from config import settings
from core.security import create_access_token
from main import app


class PantauControlPlaneTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        engine = create_engine(settings.database_url)
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT username, role FROM users WHERE is_active=1 AND role='master_admin' LIMIT 1")
            ).fetchone()
            if not row:
                row = conn.execute(text("SELECT username, role FROM users WHERE is_active=1 LIMIT 1")).fetchone()
            srv = conn.execute(text("SELECT id FROM servers WHERE is_active=1 ORDER BY id LIMIT 1")).fetchone()
        cls.token = create_access_token({"sub": row[0], "role": row[1]})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}
        cls.sample_sid = int(srv[0]) if srv else 1

    def test_unauthenticated_protected_endpoints_return_401(self) -> None:
        for ep in ["/api/auth/me", "/api/servers", f"/api/reports/server/{self.sample_sid}", "/api/master-control/status"]:
            res = self.client.get(ep)
            self.assertEqual(res.status_code, 401, f"{ep} should reject unauthenticated requests with 401")

    def test_public_health_and_status_page(self) -> None:
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json().get("status"), "ok")
        self.assertTrue(bool(h.headers.get("X-Request-ID")))
        self.assertTrue(bool(h.headers.get("X-Process-Time-Ms")))

        st = self.client.get("/api/status-page/summary")
        self.assertEqual(st.status_code, 200)
        body = st.json()
        self.assertIn("overall_status", body)
        self.assertIn("counts", body)
        self.assertIn("assets", body)
        for asset in body["assets"]:
            self.assertNotIn("hostname", asset)
            self.assertNotIn("group", asset)
        for probe in body.get("probes", []):
            self.assertNotIn("name", probe)

    def test_authenticated_endpoints_and_report_schema(self) -> None:
        for ep in [
            "/api/auth/me",
            "/api/servers",
            f"/api/servers/{self.sample_sid}",
            f"/api/servers/{self.sample_sid}/note",
            f"/api/servers/{self.sample_sid}/actions",
            "/api/problems?active_only=true",
            "/api/problems?active_only=false&period=24h&limit=50",
            "/api/problems/thresholds",
            "/api/reports/sla?range=30d",
            "/api/maintenance-windows",
            "/api/settings/thresholds",
            "/api/audit?limit=10",
            "/api/audit/meta",
            "/api/users",
            "/api/users/metadata",
            "/api/users/profile",
            "/api/master-control/status",
        ]:
            res = self.client.get(ep, headers=self.headers)
            self.assertEqual(res.status_code, 200, f"{ep} failed with {res.status_code}")

        rep = self.client.get(f"/api/reports/server/{self.sample_sid}?range=30d", headers=self.headers)
        self.assertEqual(rep.status_code, 200)
        data = rep.json()
        for key in [
            "host", "performance", "hardware_disks", "storage", "network", "services",
            "listening_ports", "firewall", "accounts", "cron", "pending_packages",
            "ssl_certs", "fim", "top_processes", "top_mem_processes", "action_history",
            "incident_summary", "incidents",
        ]:
            self.assertIn(key, data, f"Missing report section: {key}")

    def test_report_error_status_codes(self) -> None:
        bad_range = self.client.get(f"/api/reports/server/{self.sample_sid}?range=invalid", headers=self.headers)
        self.assertEqual(bad_range.status_code, 400)

        missing = self.client.get("/api/reports/server/999999?range=30d", headers=self.headers)
        self.assertEqual(missing.status_code, 404)

    def test_spa_routes_serve_html(self) -> None:
        for route in ["/", "/incidents", "/assets", "/audit", "/settings"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"SPA route {route} failed")
            self.assertIn("text/html", res.headers.get("content-type", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
