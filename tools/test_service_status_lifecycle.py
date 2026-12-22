"""Regression tests for stopped/stale monitored service status lifecycle."""

from datetime import datetime, timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from models.server import Metric, Server, ServerExtras, Service
from services.telemetry_service import process_telemetry_report
from services.workspace_service import get_server_services_payload


class _FakeQuery:
    def __init__(self, rows):
        self._rows = rows

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def group_by(self, *args, **kwargs):
        return self

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)


class _FakeDB:
    def __init__(self, query_map):
        self._query_map = query_map
        self.added = []

    def query(self, *entities):
        if len(entities) > 1:
            return _FakeQuery(self._query_map.get(entities, []))
        ent = entities[0]
        key = getattr(ent, "class_", ent)
        rows = self._query_map.get(key, [])
        if callable(rows):
            rows = rows()
        return _FakeQuery(rows)

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass


class ServiceStatusLifecycleTestCase(unittest.TestCase):
    def test_missing_service_recorded_as_down_on_non_empty_report(self) -> None:
        now = datetime(2026, 12, 22, 2, 35, 0)
        srv = SimpleNamespace(id=74, api_key="sha256:test", is_active=1, last_seen=now)
        extras = SimpleNamespace(server_id=74, updated_at=now)
        sshd = SimpleNamespace(id=200, service_name="sshd", port=22, process_name="sshd")
        legacy_systemd = SimpleNamespace(id=305, service_name="systemd", port=22, process_name="systemd")
        legacy_port = SimpleNamespace(id=308, service_name="port-22", port=22, process_name="port-22")
        mariadb = SimpleNamespace(id=249, service_name="mariadb", port=3306, process_name="mariadb")
        mysql_alias = SimpleNamespace(id=113, service_name="mysql", port=3306, process_name="mariadb")
        zabbix = SimpleNamespace(id=235, service_name="zabbix-agent2", port=10050, process_name="zabbix-agent2")

        db = _FakeDB({
            Server: [srv],
            ServerExtras: [extras],
            Service: [sshd, legacy_systemd, legacy_port, mariadb, mysql_alias, zabbix],
        })
        payload = {
            "services": [
                {"service_name": "sshd", "port": 22, "status": "up", "active_connections": 2, "health_message": "Socket listening (local)"},
                {"service_name": "mariadb", "port": 3306, "status": "up", "active_connections": 1, "health_message": "Socket listening (local)"},
            ]
        }
        with patch("services.telemetry_service.utcnow", return_value=now), \
             patch("services.telemetry_service.evaluate_server_problems", return_value=None):
            res = process_telemetry_report(db, "raw-key", payload)

        self.assertTrue(res.get("ok"))
        metrics = [x for x in db.added if isinstance(x, Metric)]
        by_sid = {m.service_id: m for m in metrics}
        self.assertEqual(by_sid[200].status, "up")
        self.assertEqual(by_sid[249].status, "up")
        self.assertNotIn(305, by_sid)
        self.assertNotIn(308, by_sid)
        self.assertNotIn(113, by_sid)
        self.assertEqual(by_sid[235].status, "down")
        self.assertEqual(by_sid[235].health_message, "Not listening / stopped")
        self.assertEqual(by_sid[235].active_connections, 0)

    def test_empty_services_payload_does_not_mark_all_down(self) -> None:
        now = datetime(2026, 12, 22, 2, 35, 0)
        srv = SimpleNamespace(id=74, api_key="sha256:test", is_active=1, last_seen=now)
        extras = SimpleNamespace(server_id=74, updated_at=now)
        sshd = SimpleNamespace(id=200, service_name="sshd", port=22, process_name="sshd")

        db = _FakeDB({
            Server: [srv],
            ServerExtras: [extras],
            Service: [sshd],
        })
        with patch("services.telemetry_service.utcnow", return_value=now), \
             patch("services.telemetry_service.evaluate_server_problems", return_value=None):
            res = process_telemetry_report(db, "raw-key", {"services": []})

        self.assertTrue(res.get("ok"))
        metrics = [x for x in db.added if isinstance(x, Metric)]
        self.assertEqual(metrics, [])

    def test_workspace_services_marks_stale_up_as_down(self) -> None:
        now = datetime(2026, 12, 22, 2, 35, 0)
        srv = SimpleNamespace(id=74, last_seen=now)
        extras = SimpleNamespace(server_id=74, units="[]", systemd_units="[]")
        zabbix = SimpleNamespace(
            id=235, service_name="zabbix-agent2", port=10050, process_name="zabbix-agent2",
            is_core=1, is_ignored=0, ignored_until=None, ignored_by=None, ignored_reason=None,
        )
        sshd = SimpleNamespace(
            id=200, service_name="sshd", port=22, process_name="sshd",
            is_core=1, is_ignored=0, ignored_until=None, ignored_by=None, ignored_reason=None,
        )
        stale_metric = SimpleNamespace(
            id=1, service_id=235, timestamp=now - timedelta(seconds=180),
            status="up", active_connections=1, response_time_ms=0, health_message="Socket listening (local)",
        )
        fresh_metric = SimpleNamespace(
            id=2, service_id=200, timestamp=now - timedelta(seconds=5),
            status="up", active_connections=2, response_time_ms=0, health_message="Socket listening (local)",
        )

        metric_calls = {"n": 0}

        def _metric_rows():
            metric_calls["n"] += 1
            return [stale_metric, fresh_metric]

        db = _FakeDB({
            Server: [srv],
            ServerExtras: [extras],
            Service: [zabbix, sshd],
            Metric: _metric_rows,
        })
        # Override multi-column aggregation queries and single-row Metric lookup
        orig_query = db.query
        by_svc = iter([stale_metric, fresh_metric])

        def _smart_query(*entities):
            if len(entities) == 2:
                return _FakeQuery([(235, 10), (200, 10)])
            if len(entities) == 1 and getattr(entities[0], "class_", entities[0]) is Metric:
                return _FakeQuery([next(by_svc)])
            return orig_query(*entities)

        db.query = _smart_query

        with patch("services.workspace_service.utcnow", return_value=now):
            out = get_server_services_payload(db, 74)

        by_name = {item["service_name"]: item for item in out["monitored_services"]}
        self.assertEqual(by_name["zabbix-agent2"]["status"], "down")
        self.assertEqual(by_name["zabbix-agent2"]["connections"], 0)
        self.assertEqual(by_name["zabbix-agent2"]["health_message"], "Not listening / stale report")
        self.assertEqual(by_name["sshd"]["status"], "up")
        self.assertEqual(by_name["sshd"]["connections"], 2)

    def test_workspace_services_marks_offline_host_services_offline(self) -> None:
        now = datetime(2026, 12, 22, 2, 35, 0)
        srv = SimpleNamespace(id=39, last_seen=now - timedelta(days=15))
        extras = SimpleNamespace(server_id=39, units="[]", systemd_units="[]")
        mariadb = SimpleNamespace(
            id=154, service_name="mariadb", port=3306, process_name="mariadb",
            is_core=1, is_ignored=0, ignored_until=None, ignored_by=None, ignored_reason=None,
        )
        db = _FakeDB({
            Server: [srv],
            ServerExtras: [extras],
            Service: [mariadb],
            Metric: [],
        })
        with patch("services.workspace_service.utcnow", return_value=now):
            out = get_server_services_payload(db, 39)
        by_name = {item["service_name"]: item for item in out["monitored_services"]}
        self.assertEqual(by_name["mariadb"]["status"], "offline")
        self.assertEqual(by_name["mariadb"]["connections"], 0)
        self.assertEqual(by_name["mariadb"]["health_message"], "Host offline")


if __name__ == "__main__":
    unittest.main()
