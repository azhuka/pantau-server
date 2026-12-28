#!/usr/bin/env python3
"""Regression tests for service self-action scoping, core-service alerts, and AI briefing freshness."""

import json
import os
import sys
import unittest
import uuid
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "server")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config import settings
from core.time_utils import utcnow
from models.command import Command
from models.problem import ServerProblem
from models.server import Server, ServerExtras, Service
from services.ai_advisor_service import _BRIEFING_CACHE, _briefing_is_stale, get_assets_briefing_ai_status
from services.ai_context_service import build_assets_briefing_context
from services.problem_helpers import _was_pantau_self_action_window
from services.problem_service import evaluate_server_problems


class V0531FixesTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = create_engine(settings.database_url)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)

    def test_self_action_window_scopes_action_target_and_start_time(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname=f"t531-self-{uuid.uuid4().hex[:6]}",
            ip_address="192.0.2.91",
            api_key=f"k-{uuid.uuid4().hex[:10]}",
            is_active=1,
            environment="production_core",
            last_seen=now,
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)
        srv_id = srv.id
        try:
            # An OTA update_agent during a service outage must NOT suppress service_down resolution.
            db.add(Command(
                server_id=srv_id,
                action="update_agent",
                params="{}",
                status="success",
                created_at=now - timedelta(minutes=2),
            ))
            # Restarting nginx must NOT suppress zabbix-agent2.
            db.add(Command(
                server_id=srv_id,
                action="restart_service",
                params=json.dumps({"service_name": "nginx"}),
                status="success",
                created_at=now - timedelta(minutes=30),
            ))
            db.commit()

            started = now - timedelta(minutes=40)
            self.assertFalse(_was_pantau_self_action_window(
                db, srv_id, started, now,
                ("restart_service", "start_service", "reload_service", "restart", "reboot_host", "poweroff_host"),
                target_service="zabbix-agent2",
                near_start_only=True,
            ))

            # Restarting zabbix-agent2 near resolution (40m after outage start) is recovery, not self-caused.
            db.add(Command(
                server_id=srv_id,
                action="restart_service",
                params=json.dumps({"service_name": "zabbix-agent2"}),
                status="success",
                created_at=now - timedelta(seconds=10),
            ))
            db.commit()
            self.assertFalse(_was_pantau_self_action_window(
                db, srv_id, started, now,
                ("restart_service", "start_service", "reload_service", "restart", "reboot_host", "poweroff_host"),
                target_service="zabbix-agent2",
                near_start_only=True,
            ))

            # Restarting zabbix-agent2 right at outage start IS self-caused.
            db.add(Command(
                server_id=srv_id,
                action="restart_service",
                params=json.dumps({"service_name": "zabbix-agent2"}),
                status="success",
                created_at=started - timedelta(seconds=15),
            ))
            db.commit()
            self.assertTrue(_was_pantau_self_action_window(
                db, srv_id, started, now,
                ("restart_service", "start_service", "reload_service", "restart", "reboot_host", "poweroff_host"),
                target_service="zabbix-agent2",
                near_start_only=True,
            ))
        finally:
            db.rollback()
            db.query(Command).filter(Command.server_id == srv_id).delete(synchronize_session=False)
            db.query(Server).filter(Server.id == srv_id).delete(synchronize_session=False)
            db.commit()
            db.close()

    def test_is_core_service_alerts_without_port_alias_duplicates(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname=f"t531-svc-{uuid.uuid4().hex[:6]}",
            ip_address="192.0.2.92",
            api_key=f"k-{uuid.uuid4().hex[:10]}",
            is_active=1,
            environment="production_core",
            last_seen=now,
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)
        extras = ServerExtras(server_id=srv.id)
        db.add(extras)
        # Custom core daemon (not in CRITICAL_SERVICES), plus legacy alias 'http' on port 80 alongside 'nginx',
        # plus duplicate 'mysql' + 'mariadb' on port 3306.
        db.add_all([
            Service(server_id=srv.id, service_name="proftpd", port=21, process_name="proftpd", is_core=1, is_ignored=0),
            Service(server_id=srv.id, service_name="http", port=80, process_name="nginx", is_core=1, is_ignored=0),
            Service(server_id=srv.id, service_name="nginx", port=80, process_name="nginx", is_core=0, is_ignored=0),
            Service(server_id=srv.id, service_name="mysql", port=3306, process_name="mariadbd", is_core=1, is_ignored=0),
            Service(server_id=srv.id, service_name="mariadb", port=3306, process_name="mariadbd", is_core=0, is_ignored=0),
        ])
        db.commit()
        srv_id = srv.id
        try:
            report = {
                "hostname": srv.hostname,
                "services": [{"name": "nginx", "port": 80, "status": "up"}],
                "units": [
                    {"name": "nginx", "active": "active", "sub": "running"},
                    {"name": "proftpd", "active": "failed", "sub": "failed"},
                    {"name": "mariadb", "active": "inactive", "sub": "dead"},
                ],
                "system": {"cpu": 5.0, "mem_total": 8000, "mem_used": 2000, "disks": [{"mount": "/", "pct": 20.0}]},
            }
            with patch("services.problem_service.queue_auto_fix_plan", return_value=[]):
                evaluate_server_problems(db, srv, report, extras)
                db.commit()

            open_keys = {
                p.key
                for p in db.query(ServerProblem).filter(ServerProblem.server_id == srv_id, ServerProblem.resolved_at.is_(None)).all()
            }
            self.assertIn("service_down:proftpd", open_keys)
            self.assertIn("service_down:mariadb", open_keys)
            self.assertNotIn("service_down:http", open_keys)
            self.assertNotIn("service_down:mysql", open_keys)
        finally:
            db.rollback()
            db.query(ServerProblem).filter(ServerProblem.server_id == srv_id).delete(synchronize_session=False)
            db.query(Service).filter(Service.server_id == srv_id).delete(synchronize_session=False)
            db.query(ServerExtras).filter(ServerExtras.server_id == srv_id).delete(synchronize_session=False)
            db.query(Server).filter(Server.id == srv_id).delete(synchronize_session=False)
            db.commit()
            db.close()

    def test_auto_discovered_monitored_service_alerts_when_down(self) -> None:
        db = self.SessionLocal()
        now = utcnow()
        srv = Server(
            hostname=f"t552-svc-{uuid.uuid4().hex[:6]}",
            ip_address="192.0.2.93",
            api_key=f"k-{uuid.uuid4().hex[:10]}",
            is_active=1,
            environment="production_core",
            last_seen=now,
        )
        db.add(srv)
        db.commit()
        db.refresh(srv)
        extras = ServerExtras(server_id=srv.id)
        db.add(extras)
        db.add_all([
            Service(server_id=srv.id, service_name="ollama", port=11434, process_name="ollama", is_core=0, is_ignored=0),
            Service(server_id=srv.id, service_name="ignored_app", port=19999, process_name="ignored_app", is_core=0, is_ignored=1),
        ])
        db.commit()
        srv_id = srv.id
        try:
            report = {
                "hostname": srv.hostname,
                "services": [],
                "units": [
                    {"name": "ollama", "active": "inactive", "sub": "dead"},
                ],
                "system": {"cpu": 5.0, "mem_total": 8000, "mem_used": 2000, "disks": [{"mount": "/", "pct": 20.0}]},
            }
            with patch("services.problem_service.queue_auto_fix_plan", return_value=[]):
                evaluate_server_problems(db, srv, report, extras)
                db.commit()

            open_keys = {
                p.key
                for p in db.query(ServerProblem).filter(ServerProblem.server_id == srv_id, ServerProblem.resolved_at.is_(None)).all()
            }
            self.assertIn("service_down:ollama", open_keys)
            self.assertNotIn("service_down:ignored_app", open_keys)
        finally:
            db.rollback()
            db.query(ServerProblem).filter(ServerProblem.server_id == srv_id).delete(synchronize_session=False)
            db.query(Service).filter(Service.server_id == srv_id).delete(synchronize_session=False)
            db.query(ServerExtras).filter(ServerExtras.server_id == srv_id).delete(synchronize_session=False)
            db.query(Server).filter(Server.id == srv_id).delete(synchronize_session=False)
            db.commit()
            db.close()

    def test_stale_ai_briefing_triggers_refresh_and_excludes_ignored(self) -> None:
        user = SimpleNamespace(id=1, allowed_server_ids=None, can_access_server=lambda _sid: True)
        now = utcnow()
        srv = SimpleNamespace(
            id=1, hostname="node1", ip_address="10.0.0.1", group_name="Default",
            environment="production_core", is_maintenance=0, last_seen=now,
        )
        p_ignored = SimpleNamespace(
            id=99, server_id=1, key="agent_stale", severity="warning",
            message="Offline", started_at=now, is_ignored=1,
        )

        class _Q:
            def __init__(self, rows):
                self._rows = rows
            def filter(self, *a, **kw):
                return self
            def order_by(self, *a, **kw):
                return self
            def limit(self, *a, **kw):
                return self
            def all(self):
                return list(self._rows)

        class _Db:
            def query(self, model):
                name = getattr(model, "__name__", "")
                if name == "Server":
                    return _Q([srv])
                if name == "ServerProblem":
                    return _Q([p_ignored])
                return _Q([])

        ctx = build_assets_briefing_context(_Db(), user)
        self.assertEqual(ctx["assets_summary"]["active_incidents"], 0)
        self.assertEqual(ctx["assets_summary"]["ignored_incidents"], 1)
        self.assertEqual(ctx["active_incidents"], [])

        _BRIEFING_CACHE.pop("all", None)
        stale_rec = {
            "status": "ready",
            "fingerprint": "old-fp",
            "payload": {"ok": True, "provider": "ollama", "model": "qwen", "analysis": {"summary": "Old alert"}},
        }
        with patch("services.ai_advisor_service._load_persisted_briefing_record", return_value=stale_rec), \
             patch("services.ai_advisor_service.build_assets_briefing_context", return_value=ctx), \
             patch("services.ai_advisor_service.get_ai_advisor_config", return_value={"provider": "openai_compatible", "model": "deepseek"}), \
             patch("services.ai_advisor_service.schedule_assets_briefing_ai") as mock_sched:
            self.assertTrue(_briefing_is_stale(stale_rec, "new-fp", {"provider": "openai_compatible", "model": "deepseek"}))
            res = get_assets_briefing_ai_status(_Db(), user)
            self.assertEqual(res["ai_status"], "pending")
            self.assertIsNone(res["analysis_payload"])
            self.assertTrue(mock_sched.called)


if __name__ == "__main__":
    unittest.main(verbosity=2)
