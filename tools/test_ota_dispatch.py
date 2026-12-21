"""Unit tests for OTA dispatch, stale timeout auto-heal, and per-host cooldown."""

from datetime import datetime, timedelta
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from models.command import Command
from models.server import ServerExtras
from services.agent_dispatch_service import (
    _in_per_host_ota_cooldown,
    _ver_tuple,
    get_pending_commands_payload,
)


class _FakeQuery:
    def __init__(self, rows):
        self._rows = rows

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)

    def update(self, values, synchronize_session=False):
        return len(self._rows)


class _FakeDB:
    def __init__(self, query_map):
        self._query_map = query_map
        self.added = []
        self.committed = False

    def query(self, model):
        key = getattr(model, "class_", model)
        rows = self._query_map.get(key, [])
        if callable(rows):
            rows = rows()
        return _FakeQuery(rows)

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        self.committed = True

    def rollback(self):
        pass


class OtaDispatchTestCase(unittest.TestCase):
    def test_ver_tuple_parses_semver(self) -> None:
        self.assertLess(_ver_tuple("v0.5.6"), _ver_tuple("0.5.10"))
        self.assertEqual(_ver_tuple("v0.5.10"), (0, 5, 10))

    def test_per_host_ota_cooldown(self) -> None:
        now = datetime(2026, 12, 21, 12, 0, 0)
        sha = "abc123"
        recent_fail = SimpleNamespace(
            params=json.dumps({"binary_sha256": sha}),
            status="failed",
            executed_at=now - timedelta(seconds=120),
            created_at=now - timedelta(seconds=120),
        )
        db_blocked = _FakeDB({Command: [recent_fail]})
        self.assertTrue(_in_per_host_ota_cooldown(db_blocked, 1, sha, now))
        self.assertFalse(_in_per_host_ota_cooldown(db_blocked, 1, "different_sha", now))

        old_success = SimpleNamespace(
            params=json.dumps({"binary_sha256": sha}),
            status="success",
            executed_at=now - timedelta(seconds=61),
            created_at=now - timedelta(seconds=61),
        )
        db_ready = _FakeDB({Command: [old_success]})
        self.assertFalse(_in_per_host_ota_cooldown(db_ready, 1, sha, now))

    def test_queues_ota_for_outdated_go_agent(self) -> None:
        cmd_calls = {"n": 0}

        def _cmd_rows():
            cmd_calls["n"] += 1
            return []

        db = _FakeDB({
            Command: _cmd_rows,
            ServerExtras: [SimpleNamespace(agent_version="0.5.9")],
        })
        srv = SimpleNamespace(id=1)
        with patch("services.agent_dispatch_service.get_go_agent_binary_meta", return_value=("/tmp/bin", "0.5.10", "deadbeef")):
            payload = get_pending_commands_payload(db, srv, is_go_agent=True)

        self.assertEqual(payload, {"ok": True, "commands": []})
        self.assertTrue(db.committed)
        self.assertEqual(len(db.added), 1)
        self.assertEqual(db.added[0].action, "update_agent")
        self.assertIn("deadbeef", db.added[0].params)


if __name__ == "__main__":
    unittest.main(verbosity=2)
