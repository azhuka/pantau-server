"""Tests for intelligent offline diagnosis, pre-offline correlation, and potential risks."""

import json
import unittest
import uuid
from datetime import timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from config import settings
from core.security import create_access_token
from core.time_utils import utcnow
from main import app
from models.problem import ServerProblem
from models.server import Server, SystemSnapshot
from services.problem_service import check_server_stale


class IncidentIntelligenceTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        cls.engine = create_engine(settings.database_url)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        cls.sid = uuid.uuid4().hex
        with cls.engine.begin() as conn:
            row = conn.execute(
                text("SELECT id, username, role FROM users WHERE is_active=1 AND role='master_admin' LIMIT 1")
            ).fetchone()
            conn.execute(
                text(
                    "INSERT INTO sessions (sid, user_id, ip_address, expires_at, created_at) "
                    "VALUES (:sid, :uid, '127.0.0.1', :exp, :now)"
                ),
                {"sid": cls.sid, "uid": int(row[0]), "exp": utcnow() + timedelta(hours=1), "now": utcnow()},
            )
        cls.token = create_access_token({"sub": row[1], "role": row[2], "uid": int(row[0]), "jti": cls.sid})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    @classmethod
    def tearDownClass(cls) -> None:
        with cls.engine.begin() as conn:
            conn.execute(text("DELETE FROM sessions WHERE sid = :sid"), {"sid": cls.sid})

    def test_offline_diagnosis_distinguishes_probe_outcomes_and_pre_offline_pressure(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname="intel-offline-node",
            ip_address="192.0.2.55",
            api_key=f"intel-key-{uuid.uuid4().hex[:8]}",
            is_active=1,
            tier=1,
            last_seen=now - timedelta(minutes=4),
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)

        try:
            db.add(SystemSnapshot(
                server_id=srv.id,
                timestamp=now - timedelta(minutes=5),
                cpu=96.5,
                mem_total=1000,
                mem_used=950,
                mem_avail=50,
                swap_total=0,
                swap_used=0,
                procs=0,
                uptime_secs=0,
            ))
            db.commit()

            # 1. Agent down (TCP/SSH reachable)
            with patch("services.problem_service.is_within_server_startup_grace", return_value=False), \
                 patch("services.problem_service.SERVER_STARTED_AT", now - timedelta(minutes=10)), \
                 patch("services.problem_service._probe_host_reachability", return_value=(True, True)):
                check_server_stale(db, srv, now=now)
            prob = db.query(ServerProblem).filter(ServerProblem.server_id == srv.id, ServerProblem.key == "agent_stale").first()
            self.assertIsNotNone(prob)
            ctx = json.loads(prob.context)
            self.assertEqual(ctx["offline_reason"], "agent_down")
            self.assertTrue(ctx["tcp_reachable"])
            self.assertTrue(any("RAM was at 95.0%" in s for s in ctx["pre_offline_signals"]))

            # 2. Ping OK, SSH unreachable
            prob.updated_at = now - timedelta(seconds=60)
            db.commit()
            with patch("services.problem_service._probe_host_reachability", return_value=(False, True)):
                check_server_stale(db, srv, now=now)
            db.refresh(prob)
            ctx = json.loads(prob.context)
            self.assertEqual(ctx["offline_reason"], "ssh_unreachable")
            self.assertIn("SSH Unreachable", prob.message)

            # 3. Network/Host down (both fail)
            prob.updated_at = now - timedelta(seconds=60)
            db.commit()
            with patch("services.problem_service._probe_host_reachability", return_value=(False, False)):
                check_server_stale(db, srv, now=now)
            db.refresh(prob)
            ctx = json.loads(prob.context)
            self.assertEqual(ctx["offline_reason"], "network_or_host_down")
            self.assertIn("Server Offline", prob.message)

            # 4. Duplicate active agent_stale rows are auto-deduplicated
            db.add(ServerProblem(
                server_id=srv.id,
                key="agent_stale",
                severity="critical",
                message="Duplicate stale",
                started_at=now,
                updated_at=now,
            ))
            db.commit()
            with patch("services.problem_service._probe_host_reachability", return_value=(False, False)):
                check_server_stale(db, srv, now=now)
            active_count = db.query(ServerProblem).filter(
                ServerProblem.server_id == srv.id,
                ServerProblem.key == "agent_stale",
                ServerProblem.resolved_at.is_(None),
            ).count()
            self.assertEqual(active_count, 1)
        finally:
            db.rollback()
            sid = srv.id if "id" in srv.__dict__ else None
            if sid is not None:
                db.query(ServerProblem).filter(ServerProblem.server_id == sid).delete()
                db.query(SystemSnapshot).filter(SystemSnapshot.server_id == sid).delete()
                db.query(Server).filter(Server.id == sid).delete()
                db.commit()
            db.close()

    def test_potential_risks_endpoint_detects_headroom_and_flapping(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname="intel-risk-node",
            ip_address="192.0.2.56",
            api_key=f"risk-key-{uuid.uuid4().hex[:8]}",
            is_active=1,
            tier=1,
            last_seen=now - timedelta(seconds=5),
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)

        try:
            # 82% RAM approaches default 85% warn threshold; 2 resolved agent_stale in 24h -> flapping
            db.add(SystemSnapshot(
                server_id=srv.id,
                timestamp=now,
                cpu=25.0,
                mem_total=1000,
                mem_used=820,
                mem_avail=180,
                swap_total=0,
                swap_used=0,
                procs=0,
                uptime_secs=0,
            ))
            for idx in range(2):
                db.add(ServerProblem(
                    server_id=srv.id,
                    key="agent_stale",
                    severity="critical",
                    message="Agent silent",
                    started_at=now - timedelta(hours=3 - idx),
                    resolved_at=now - timedelta(hours=2 - idx),
                    updated_at=now - timedelta(hours=2 - idx),
                ))
            db.commit()

            res = self.client.get("/api/problems/risks", headers=self.headers)
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertTrue(body.get("ok"))
            host_risks = [r for r in body["risks"] if r["server_id"] == srv.id]
            r_types = {r["risk_type"] for r in host_risks}
            self.assertIn("resource_headroom", r_types)
            self.assertIn("flapping_instability", r_types)
        finally:
            db.rollback()
            sid = srv.id if "id" in srv.__dict__ else None
            if sid is not None:
                db.query(ServerProblem).filter(ServerProblem.server_id == sid).delete()
                db.query(SystemSnapshot).filter(SystemSnapshot.server_id == sid).delete()
                db.query(Server).filter(Server.id == sid).delete()
                db.commit()
            db.close()

    def test_terminal_unlock_blocked_when_agent_offline(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname="offline-term-node",
            ip_address="192.0.2.57",
            api_key=f"term-key-{uuid.uuid4().hex[:8]}",
            is_active=1,
            tier=1,
            last_seen=now - timedelta(minutes=5),
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)
        try:
            res = self.client.post(
                f"/api/servers/{srv.id}/terminal/unlock",
                headers=self.headers,
                json={"password": "any", "duration_minutes": 15},
            )
            self.assertEqual(res.status_code, 409)
            self.assertIn("offline", res.json().get("detail", "").lower())
        finally:
            db.query(Server).filter(Server.id == srv.id).delete()
            db.commit()
            db.close()

    def test_retention_prune_reaps_stuck_executing_commands(self) -> None:
        from models.command import Command
        from services.problem_service import run_retention_prune

        db = self.SessionLocal()
        now = utcnow()
        cmd = Command(
            server_id=1,
            action="fim_scan",
            status="executing",
            created_at=now - timedelta(minutes=20),
        )
        db.add(cmd)
        db.commit()
        db.refresh(cmd)
        try:
            run_retention_prune(db)
            db.refresh(cmd)
            self.assertEqual(cmd.status, "failed")
            self.assertIn("timed out", cmd.result or "")
        finally:
            db.query(Command).filter(Command.id == cmd.id).delete()
            db.commit()
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
