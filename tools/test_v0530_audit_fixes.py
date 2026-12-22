"""Regression tests for critical runtime, RBAC, masking, and incident-triage bugs fixed in v0.5.30."""

from datetime import datetime
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from core.utils import mask_master_actor
from models.misc import AuditLog
from models.user import User
from services.agent_dispatch_service import create_log_request_entry
from services.ai_advisor_service import _scope_key_for_user
from services.ai_context_service import build_assets_briefing_context, build_incident_context
from services.auto_fix_service import evaluate_auto_fix_plan
from services.problem_service import _collect_operator_stopped_services
from services.report_service import _collect_incident_stats
from services.user_service import get_user_metadata_payload


class _FakeQuery:
    def __init__(self, rows):
        self._rows = rows

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def group_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def offset(self, *args, **kwargs):
        return self

    def update(self, *args, **kwargs):
        return len(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)


class _FakeDB:
    def __init__(self, query_map=None):
        self._query_map = query_map or {}
        self.added = []
        self.committed = False

    def query(self, *entities):
        if len(entities) > 1:
            rows = self._query_map.get(entities, [])
            return _FakeQuery(rows() if callable(rows) else rows)
        key = getattr(entities[0], "class_", entities[0])
        rows = self._query_map.get(key, [])
        return _FakeQuery(rows() if callable(rows) else rows)

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = 1

    def rollback(self):
        pass


class AuditRegressionTestCase(unittest.TestCase):
    def test_shell_log_request_audit_uses_meta_not_details(self) -> None:
        from models.command import LogRequest
        from models.server import Server

        srv = SimpleNamespace(id=1, hostname="pantau-server", is_active=1, allow_web_terminal=1, last_seen=datetime(2026, 12, 22, 4, 0, 0))
        actor = SimpleNamespace(
            id=5,
            username="op1",
            is_master_admin=False,
            can_access_server=lambda sid: True,
            has_perm=lambda p: True,
        )
        db = _FakeDB({Server: [srv], LogRequest: []})
        with patch("services.agent_dispatch_service.is_agent_online", return_value=True), \
             patch("core.security.is_terminal_unlocked", return_value=True):
            res = create_log_request_entry(db, actor, {"server_id": 1, "unit": "SHELL", "lines": 100, "detail": "whoami"})
        self.assertIn("id", res)
        audits = [x for x in db.added if isinstance(x, AuditLog)]
        self.assertEqual(len(audits), 1)
        self.assertEqual(audits[0].meta, "Interactive shell request queued")

    def test_scoped_user_allowed_server_ids_in_ai_services(self) -> None:
        scoped = User(username="op1", password_hash="x", role="operator", allowed_server_ids="[74]")
        self.assertEqual(_scope_key_for_user(scoped), "74")

        prob = SimpleNamespace(id=9, server_id=70, key="cpu_usage", severity="warning", message="x", tip="y", started_at=None, resolved_at=None, context=None)
        from models.problem import ServerProblem
        db = _FakeDB({ServerProblem: [prob]})
        with self.assertRaises(HTTPException) as ctx:
            build_incident_context(db, 9, user=scoped)
        self.assertEqual(ctx.exception.status_code, 403)

        empty_scoped = User(username="op2", password_hash="x", role="operator", allowed_server_ids="[]")
        out = build_assets_briefing_context(db, user=empty_scoped)
        self.assertEqual(out["assets_summary"]["total"], 0)

    def test_port_conflict_is_blocked_in_auto_fix(self) -> None:
        now = datetime(2026, 12, 22, 4, 0, 0)
        srv = SimpleNamespace(id=74, auto_fix_enabled=True, last_seen=now, is_maintenance=0, maintenance_until=None)
        policy = {"enabled": True, "modes": {"service_down": "auto"}}
        plan = evaluate_auto_fix_plan(
            _FakeDB(),
            srv,
            "service_down:nginx",
            {},
            now,
            policy=policy,
            journal_excerpt="listen tcp 0.0.0.0:80: bind: address already in use",
        )
        self.assertEqual(plan["status"], "blocked")
        self.assertEqual(plan["root_cause"], "port_conflict")

    def test_collect_operator_stopped_services_matches_stop_service_action(self) -> None:
        from models.command import Command
        from models.server import Service

        now = datetime(2026, 12, 22, 4, 0, 0)
        srv = SimpleNamespace(id=74)
        cmd = SimpleNamespace(action="stop_service", status="success", params=json.dumps({"service_name": "zabbix-agent2.service"}), issued_by="op1")
        db = _FakeDB({Service: [], Command: [cmd]})
        op_map = _collect_operator_stopped_services(db, srv, now)
        self.assertEqual(op_map.get("zabbix-agent2"), "op1")

    def test_report_incident_stats_does_not_reference_property_is_active(self) -> None:
        from models.problem import ServerProblem

        fake_rows = [("warning", 3, 2, 1, 120.0)]
        db = _FakeDB()
        orig_query = db.query

        def _q(*entities):
            if len(entities) == 5 and entities[0] is ServerProblem.severity:
                return _FakeQuery(fake_rows)
            return orig_query(*entities)

        db.query = _q
        summary, _ = _collect_incident_stats(db, [74], 74, datetime(2026, 12, 1))
        self.assertEqual(summary["active_incidents"], 2)
        self.assertEqual(summary["resolved_incidents"], 1)

    def test_user_metadata_filters_servers_for_scoped_operator(self) -> None:
        from models.server import Server

        s1 = SimpleNamespace(id=1, hostname="s1", ip_address="1.1.1.1")
        scoped = User(username="op1", password_hash="x", role="operator", allowed_server_ids="[1]")
        empty_scoped = SimpleNamespace(get_allowed_server_ids=lambda: [])
        db = _FakeDB({(Server.id, Server.hostname, Server.ip_address): [s1]})
        self.assertEqual(len(get_user_metadata_payload(db, scoped)["servers"]), 1)
        self.assertEqual(get_user_metadata_payload(db, empty_scoped)["servers"], [])

    def test_mask_master_actor_helper(self) -> None:
        self.assertEqual(mask_master_actor("master-admin", {"master-admin"}), "System")
        self.assertEqual(mask_master_actor("op1", {"master-admin"}), "op1")
        self.assertEqual(mask_master_actor("master-admin", set()), "master-admin")


if __name__ == "__main__":
    unittest.main()
