"""Automated integration & API contract test suite for Pantau Server."""

import unittest
import uuid
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from config import settings
from core.security import create_access_token
from core.time_utils import utcnow
from main import app


class PantauControlPlaneTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        cls.engine = create_engine(settings.database_url)
        cls.sid = uuid.uuid4().hex
        with cls.engine.begin() as conn:
            row = conn.execute(
                text("SELECT id, username, role FROM users WHERE is_active=1 AND role='master_admin' LIMIT 1")
            ).fetchone()
            if not row:
                row = conn.execute(text("SELECT id, username, role FROM users WHERE is_active=1 LIMIT 1")).fetchone()
            srv = conn.execute(text("SELECT id FROM servers WHERE is_active=1 ORDER BY id LIMIT 1")).fetchone()
            conn.execute(
                text(
                    "INSERT INTO sessions (sid, user_id, ip_address, expires_at, created_at) "
                    "VALUES (:sid, :uid, '127.0.0.1', :exp, :now)"
                ),
                {"sid": cls.sid, "uid": int(row[0]), "exp": utcnow() + timedelta(hours=1), "now": utcnow()},
            )
        cls.token = create_access_token({"sub": row[1], "role": row[2], "uid": int(row[0]), "jti": cls.sid})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}
        cls.sample_sid = int(srv[0]) if srv else 1

    @classmethod
    def tearDownClass(cls) -> None:
        with cls.engine.begin() as conn:
            conn.execute(text("DELETE FROM sessions WHERE sid = :sid"), {"sid": cls.sid})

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

        sv = self.client.get("/api/system/version")
        self.assertEqual(sv.status_code, 200)
        self.assertIn("application/json", sv.headers.get("content-type", ""))
        self.assertTrue(bool(sv.json().get("version")))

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
            self.assertIn("default-src 'self'", res.headers.get("content-security-policy", ""))

    def test_token_without_jti_is_rejected(self) -> None:
        legacy_token = create_access_token({"sub": "master-admin", "role": "master_admin"})
        res = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {legacy_token}"})
        self.assertEqual(res.status_code, 401)

    def test_cookie_auth_and_csrf_protection(self) -> None:
        cookie_client = TestClient(app)
        cookie_client.cookies.set("pantau_session", self.token)
        cookie_client.cookies.set("pantau_csrf", "csrf-test-token")

        me_res = cookie_client.get("/api/auth/me")
        self.assertEqual(me_res.status_code, 200)

        no_csrf = cookie_client.post(f"/api/servers/{self.sample_sid}/terminal/lock")
        self.assertEqual(no_csrf.status_code, 403)

        bad_csrf = cookie_client.post(
            f"/api/servers/{self.sample_sid}/terminal/lock",
            headers={"X-CSRF-Token": "wrong-token"},
        )
        self.assertEqual(bad_csrf.status_code, 403)

        ok_csrf = cookie_client.post(
            f"/api/servers/{self.sample_sid}/terminal/lock",
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        self.assertNotEqual(ok_csrf.status_code, 403)

    def test_public_label_opt_in_and_logout_all(self) -> None:
        # Update public_label on sample server, verify /api/status-page/summary reflects it, then clear it
        upd = self.client.put(
            f"/api/servers/{self.sample_sid}",
            headers=self.headers,
            json={"public_label": "Edge Gateway 01"},
        )
        self.assertEqual(upd.status_code, 200)
        st = self.client.get("/api/status-page/summary")
        self.assertEqual(st.status_code, 200)
        labels = [a["label"] for a in st.json()["assets"]]
        self.assertIn("Edge Gateway 01", labels)
        self.client.put(f"/api/servers/{self.sample_sid}", headers=self.headers, json={"public_label": ""})

        # Create a disposable session and revoke all sessions for a temporary user via /api/auth/logout-all
        extra_sid = uuid.uuid4().hex
        with self.engine.begin() as conn:
            uid = int(conn.execute(text("SELECT user_id FROM sessions WHERE sid = :sid"), {"sid": self.sid}).scalar())
            conn.execute(
                text(
                    "INSERT INTO sessions (sid, user_id, ip_address, expires_at, created_at) "
                    "VALUES (:sid, :uid, '127.0.0.1', :exp, :now)"
                ),
                {"sid": extra_sid, "uid": uid, "exp": utcnow() + timedelta(hours=1), "now": utcnow()},
            )
            row = conn.execute(text("SELECT username, role FROM users WHERE id = :uid"), {"uid": uid}).fetchone()
        extra_tok = create_access_token({"sub": row[0], "role": row[1], "uid": uid, "jti": extra_sid})
        res = self.client.post("/api/auth/logout-all", headers={"Authorization": f"Bearer {extra_tok}"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ok"))
        me_after = self.client.get("/api/auth/me", headers=self.headers)
        self.assertEqual(me_after.status_code, 401)
        # Restore self.sid so other tests/teardown stay clean
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO sessions (sid, user_id, ip_address, expires_at, created_at) "
                    "VALUES (:sid, :uid, '127.0.0.1', :exp, :now)"
                ),
                {"sid": self.sid, "uid": uid, "exp": utcnow() + timedelta(hours=1), "now": utcnow()},
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
