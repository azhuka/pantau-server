#!/usr/bin/env python3
"""Automated Runtime Tests for Proxmox HA Power-Off Protection & System Guardrails."""

import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, "/home/bos/pantau-server/server")
os.environ["PYTHONPATH"] = "/home/bos/pantau-server/server"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config import settings
from main import app
from core.security import create_access_token
from models.user import User
from models.server import Server
from models.misc import AuditLog

client = TestClient(app)
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class TestProxmoxHAAndGuardrails(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()
        cls.master = cls.db.query(User).filter(User.username == "master-admin").first()
        if not cls.master:
            raise RuntimeError("master-admin user not found in database")

        token = create_access_token({"sub": cls.master.username, "role": cls.master.role})
        cls.headers = {"Authorization": f"Bearer {token}"}

        cls.ha_srv = Server(
            hostname="test-proxmox-ha-guard",
            ip_address="127.0.0.250",
            api_key="test-ha-guard-key-0000",
            is_active=1,
            is_proxmox_ha=1,
            last_seen=datetime.utcnow(),
        )
        cls.db.add(cls.ha_srv)
        cls.db.commit()
        cls.db.refresh(cls.ha_srv)
        cls.sid = cls.ha_srv.id

    @classmethod
    def tearDownClass(cls):
        cls.db.query(AuditLog).filter(AuditLog.server_id == cls.sid).delete()
        cls.db.query(Server).filter(Server.id == cls.sid).delete()
        cls.db.commit()
        cls.db.close()

    def test_01_proxmox_ha_blocks_poweroff_host(self):
        resp = client.post(
            f"/api/servers/{self.sid}/actions",
            headers=self.headers,
            json={"action": "poweroff_host", "params": {"password": "dummy"}},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Proxmox HA", resp.json().get("detail", ""))

    def test_02_critical_service_stop_blocked(self):
        for svc in ("sshd", "agent_pantau", "pantau-server"):
            resp = client.post(
                f"/api/servers/{self.sid}/actions",
                headers=self.headers,
                json={"action": "stop_service", "params": {"name": svc}},
            )
            self.assertEqual(resp.status_code, 400, f"Expected 400 stopping {svc}")

    def test_03_critical_process_kill_blocked(self):
        resp = client.post(
            f"/api/servers/{self.sid}/actions",
            headers=self.headers,
            json={"action": "kill_process", "params": {"pid": 1, "pname": "systemd"}},
        )
        self.assertEqual(resp.status_code, 400)

    def test_04_management_port_block_rejected(self):
        for port in ("22", "8400"):
            resp = client.post(
                f"/api/servers/{self.sid}/actions",
                headers=self.headers,
                json={"action": "firewall_port_rule", "params": {"port": port, "rule": "deny"}},
            )
            self.assertEqual(resp.status_code, 400, f"Expected 400 blocking port {port}")

    def test_05_critical_system_user_lock_blocked(self):
        for uname in ("root", "pantau"):
            resp = client.post(
                f"/api/servers/{self.sid}/actions",
                headers=self.headers,
                json={"action": "lock_user", "params": {"username": uname}},
            )
            self.assertEqual(resp.status_code, 400, f"Expected 400 locking {uname}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
