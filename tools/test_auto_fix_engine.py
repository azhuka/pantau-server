"""Unit tests for the deterministic Smart Auto-Fix Engine."""

import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

from services.auto_fix_service import (  # noqa: E402
    DEFAULT_AUTO_FIX_POLICY,
    _is_ip_whitelisted,
    classify_service_failure,
    evaluate_auto_fix_plan,
)


def _mock_server(**kwargs):
    srv = MagicMock()
    srv.id = kwargs.get("id", 1)
    srv.hostname = kwargs.get("hostname", "web-01")
    srv.ip_address = kwargs.get("ip_address", "10.10.10.5")
    srv.last_seen = kwargs.get("last_seen", datetime(2026, 12, 3, 7, 59, 45))
    srv.auto_fix_enabled = kwargs.get("auto_fix_enabled", 1)
    srv.maintenance_until = kwargs.get("maintenance_until", None)
    return srv


def _mock_db(recent_cmds=None):
    db = MagicMock()
    q = db.query.return_value
    q.filter.return_value.order_by.return_value.all.return_value = recent_cmds or []
    q.filter.return_value.first.return_value = None
    return db


class AutoFixEngineTests(unittest.TestCase):
    def test_root_cause_classifier(self):
        self.assertEqual(classify_service_failure("", operator_stopped=True), "operator_stopped")
        self.assertEqual(classify_service_failure("", is_oom=True), "oom_killed")
        self.assertEqual(classify_service_failure("nginx: [emerg] unknown directive 'foo'"), "config_error")
        self.assertEqual(classify_service_failure("bind() to 0.0.0.0:80 failed (98: Address already in use)"), "port_conflict")
        self.assertEqual(classify_service_failure("Main process exited, code=killed, status=11/SEGV"), "transient_crash")

    def test_service_down_guardrails(self):
        now = datetime(2026, 12, 3, 8, 0, 0)
        srv = _mock_server(auto_fix_enabled=1)
        db = _mock_db()

        # Database service and Pantau self-services must be blocked
        plan_db = evaluate_auto_fix_plan(db, srv, "service_down:mysql", {}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan_db["status"], "blocked")
        self.assertEqual(plan_db["root_cause"], "stateful_database")

        plan_self = evaluate_auto_fix_plan(db, srv, "service_down:pantau-server", {}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan_self["status"], "blocked")
        self.assertEqual(plan_self["root_cause"], "core_os_unit")

        # Config error must be blocked
        plan_cfg = evaluate_auto_fix_plan(
            db, srv, "service_down:nginx", {}, now,
            policy=DEFAULT_AUTO_FIX_POLICY, journal_excerpt="nginx: configuration file /etc/nginx/nginx.conf test failed",
        )
        self.assertEqual(plan_cfg["status"], "blocked")
        self.assertEqual(plan_cfg["root_cause"], "config_error")

        # OOM killed must only suggest (never auto-execute)
        plan_oom = evaluate_auto_fix_plan(db, srv, "service_down:php8.2-fpm", {}, now, policy=DEFAULT_AUTO_FIX_POLICY, is_oom=True)
        self.assertEqual(plan_oom["status"], "suggested")
        self.assertEqual(plan_oom["root_cause"], "oom_killed")

        # Transient crash on opt-in host -> auto_ready
        plan_ok = evaluate_auto_fix_plan(db, srv, "service_down:nginx", {}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan_ok["status"], "auto_ready")
        self.assertEqual(plan_ok["actions"][0]["action"], "restart")

    def test_maintenance_mode_skips_autofix(self):
        now = datetime(2026, 12, 3, 8, 0, 0)
        srv = _mock_server(maintenance_until=now + timedelta(minutes=30))
        plan = evaluate_auto_fix_plan(_mock_db(), srv, "service_down:nginx", {}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan["status"], "skipped")

    def test_ssh_whitelist_and_target_selection(self):
        now = datetime(2026, 12, 3, 8, 0, 0)
        srv = _mock_server(ip_address="10.10.10.5", auto_fix_enabled=1)
        self.assertTrue(_is_ip_whitelisted("127.0.0.1", srv, []))
        self.assertTrue(_is_ip_whitelisted("10.10.10.5", srv, []))
        self.assertTrue(_is_ip_whitelisted("192.168.50.12", srv, ["192.168.50.0/24"]))
        self.assertFalse(_is_ip_whitelisted("45.33.32.156", srv, ["192.168.50.0/24"]))

        ctx = {
            "failed": 35,
            "invalid_users": 5,
            "source_ips": {
                "127.0.0.1": 50,
                "192.168.50.12": 40,
                "45.33.32.156": 25,
                "198.51.100.2": 12,
                "203.0.113.9": 2,  # below threshold
            },
        }
        policy = {**DEFAULT_AUTO_FIX_POLICY, "ip_whitelist": ["192.168.50.0/24"]}
        plan = evaluate_auto_fix_plan(_mock_db(), srv, "failed_logins", ctx, now, policy=policy)
        self.assertEqual(plan["status"], "suggested")
        blocked_ips = [a["params"]["ip"] for a in plan["actions"]]
        self.assertEqual(blocked_ips, ["45.33.32.156", "198.51.100.2"])

    def test_disk_cleanup_and_agent_ota_plans(self):
        now = datetime(2026, 12, 3, 8, 0, 0)
        srv = _mock_server(auto_fix_enabled=1)

        plan_disk = evaluate_auto_fix_plan(_mock_db(), srv, "disk_usage:/", {"mount": "/", "pct": 92.4}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan_disk["status"], "suggested")
        self.assertEqual(plan_disk["actions"][0]["action"], "cleanup_disk_safe")

        plan_ota = evaluate_auto_fix_plan(_mock_db(), srv, "agent_outdated", {"agent_version": "4.0.0"}, now, policy=DEFAULT_AUTO_FIX_POLICY)
        self.assertEqual(plan_ota["status"], "auto_ready")
        self.assertEqual(plan_ota["actions"][0]["action"], "update_agent")


if __name__ == "__main__":
    unittest.main()
