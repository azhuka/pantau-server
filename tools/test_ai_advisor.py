"""Unit tests for AI Advisor context builders, secret redaction, RBAC, and error formatting."""

import json
import os
import sys
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from core.time_utils import utcnow
from schemas.ai_advisor import AiLogAnalyzeRequest
from services.ai_advisor_service import (
    _raise_for_provider_status,
    analyze_host_health,
    analyze_host_logs,
    generate_assets_briefing,
)
from services.ai_context_service import build_assets_briefing_context, build_host_health_context, redact_secrets


class _FakeQuery:
    def __init__(self, items):
        self._items = items

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def first(self):
        return self._items[0] if self._items else None

    def all(self):
        return list(self._items)


class AiAdvisorTestCase(unittest.TestCase):
    def test_log_analyze_schema_bounds(self) -> None:
        with self.assertRaises(ValidationError):
            AiLogAnalyzeRequest(source="AUTH", log_text="short")
        with self.assertRaises(ValidationError):
            AiLogAnalyzeRequest(source="AUTH", log_text="x" * 12001)
        valid = AiLogAnalyzeRequest(source="AUTH", log_text="sshd[123]: Failed password for root")
        self.assertEqual(valid.source, "AUTH")

    def test_redact_secrets_strips_tokens_passwords_and_master_admin(self) -> None:
        raw = "Authorization: Bearer abc.def.ghi api_key=AIzaSecret123 master-admin logged in"
        cleaned = redact_secrets(raw)
        self.assertNotIn("abc.def.ghi", cleaned)
        self.assertNotIn("AIzaSecret123", cleaned)
        self.assertNotIn("master-admin", cleaned.lower())
        self.assertIn("System", cleaned)

    def test_raise_for_provider_status_surfaces_redacted_429_detail(self) -> None:
        req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/test")
        resp = httpx.Response(
            429,
            request=req,
            json={"error": {"message": "Quota exceeded for metric free_tier_requests, limit: 0"}},
        )
        with self.assertRaises(RuntimeError) as ctx:
            _raise_for_provider_status(resp, "Gemini")
        self.assertIn("HTTP 429", str(ctx.exception))
        self.assertIn("limit: 0", str(ctx.exception))

    def test_viewer_blocked_from_new_ai_requests(self) -> None:
        viewer = SimpleNamespace(
            id=2,
            username="viewer1",
            is_viewer=True,
            allowed_server_ids=[1],
            can_access_server=lambda sid: sid == 1,
        )
        db = MagicMock()
        with self.assertRaises(HTTPException) as ctx1:
            analyze_host_logs(db, 1, "AUTH", "sshd failed login attempt line", viewer)
        self.assertEqual(ctx1.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx2:
            generate_assets_briefing(db, viewer, force_refresh=True)
        self.assertEqual(ctx2.exception.status_code, 403)

    def test_unauthorized_server_blocked(self) -> None:
        op = SimpleNamespace(
            id=3,
            username="op1",
            is_viewer=False,
            allowed_server_ids=[2],
            can_access_server=lambda sid: sid == 2,
        )
        db = MagicMock()
        with self.assertRaises(HTTPException) as ctx:
            analyze_host_health(db, 1, op, force_refresh=True)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_context_builders_compute_online_status_without_model_attribute(self) -> None:
        now = utcnow()
        srv_online = SimpleNamespace(
            id=1,
            hostname="web-01",
            ip_address="10.0.0.10",
            group_name="prod",
            environment="production_core",
            is_proxmox_ha=False,
            is_isolated_net=False,
            is_maintenance=False,
            last_seen=now - timedelta(seconds=10),
        )
        srv_offline = SimpleNamespace(
            id=2,
            hostname="db-01",
            ip_address="10.0.0.11",
            group_name="prod",
            environment="production_core",
            is_proxmox_ha=False,
            is_isolated_net=False,
            is_maintenance=False,
            last_seen=now - timedelta(minutes=10),
        )
        user = SimpleNamespace(
            id=1,
            allowed_server_ids=None,
            can_access_server=lambda sid: True,
        )

        db = MagicMock()

        def query_side_effect(model):
            name = getattr(model, "__name__", "")
            if name == "Server":
                return _FakeQuery([srv_online, srv_offline])
            return _FakeQuery([])

        db.query.side_effect = query_side_effect

        _, hctx = build_host_health_context(db, 1, user)
        self.assertTrue(hctx["host"]["is_online"])

        bctx = build_assets_briefing_context(db, user)
        self.assertEqual(bctx["assets_summary"]["total"], 2)
        self.assertEqual(bctx["assets_summary"]["online"], 1)
        self.assertEqual(bctx["assets_summary"]["offline"], 1)

    @patch("services.ai_advisor_service._call_provider_text")
    @patch("services.ai_advisor_service._require_ready_config")
    def test_analyze_host_logs_redacts_and_records_audit(self, mock_cfg, mock_call) -> None:
        mock_cfg.return_value = {
            "provider": "gemini",
            "endpoint_url": "https://generativelanguage.googleapis.com/v1beta",
            "model": "gemini-2.5-flash",
            "api_key": "fake-key",
            "timeout_seconds": 25,
        }
        mock_call.return_value = json.dumps({
            "summary": "Detected repeated SSH auth failures.",
            "root_causes": [{"likelihood": "high", "cause": "Invalid password", "evidence": "Failed password"}],
            "impacts": ["Potential brute force noise"],
            "solutions": [{"order": 1, "title": "Inspect auth log", "steps": "Check source IP", "suggested_command": "journalctl -u ssh -n 20", "risk": "low"}],
        })
        op = SimpleNamespace(
            id=99,
            username="op_test",
            is_viewer=False,
            can_access_server=lambda sid: True,
        )
        db = MagicMock()
        res = analyze_host_logs(db, 1, "AUTH", "Failed password with api_key=SECRET999", op)
        self.assertTrue(res["ok"])
        self.assertEqual(res["analysis"]["summary"], "Detected repeated SSH auth failures.")
        sent_prompt = mock_call.call_args.kwargs["user_prompt"]
        self.assertNotIn("SECRET999", sent_prompt)
        self.assertTrue(db.add.called)
        self.assertTrue(db.commit.called)

    @patch("services.ai_advisor_service.build_incident_context")
    def test_viewer_can_read_persisted_incident_ai_analysis(self, mock_ctx) -> None:
        from datetime import datetime, timezone
        from services.ai_advisor_service import _ANALYSIS_CACHE, _problem_context_hash, get_incident_ai_status

        _ANALYSIS_CACHE.pop(777, None)
        prob_stub = SimpleNamespace(severity="critical", message="Disk usage critical on /var.", context=None)
        persisted = {
            "ok": True,
            "problem_id": 777,
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "generated_at": "2026-12-14T10:00:00",
            "context_hash": _problem_context_hash(prob_stub),
            "cached": False,
            "analysis": {
                "summary": "Disk usage critical on /var.",
                "root_causes": [{"likelihood": "high", "cause": "Log growth", "evidence": "/var/log at 95%"}],
                "impacts": ["Service writes may fail"],
                "solutions": [{"order": 1, "title": "Inspect /var/log", "steps": "Check largest files", "suggested_command": "du -sh /var/log/*", "risk": "low"}],
            },
        }
        prob = SimpleNamespace(
            id=777,
            severity=prob_stub.severity,
            message=prob_stub.message,
            context=prob_stub.context,
            ai_status="ready",
            ai_error=None,
            ai_analyzed_at=datetime.now(timezone.utc),
            ai_analysis=json.dumps(persisted),
        )
        mock_ctx.return_value = (prob, {"incident": {"id": 777}})
        viewer = SimpleNamespace(id=55, is_viewer=True, allowed_server_ids=None)
        res = get_incident_ai_status(MagicMock(), 777, viewer)
        self.assertTrue(res["ok"])
        self.assertEqual(res["ai_status"], "ready")
        self.assertEqual(res["analysis_payload"]["analysis"]["summary"], "Disk usage critical on /var.")

    @patch("services.ai_advisor_service.SessionLocal")
    @patch("services.ai_advisor_service.get_ai_advisor_config")
    def test_run_auto_incident_analysis_marks_unavailable_when_disabled(self, mock_cfg, mock_sess_local) -> None:
        from services.ai_advisor_service import run_auto_incident_analysis

        prob = SimpleNamespace(id=888, ai_status=None, ai_error=None, ai_analysis=None, ai_analyzed_at=None)
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = prob
        mock_sess_local.return_value = db
        mock_cfg.return_value = {"enabled": False, "provider": "gemini", "api_key": ""}

        run_auto_incident_analysis(888)
        self.assertEqual(prob.ai_status, "unavailable")
        self.assertTrue(db.commit.called)
        self.assertTrue(db.close.called)

    def test_viewer_can_read_persisted_host_health_summary(self) -> None:
        from datetime import datetime, timezone
        from services.ai_advisor_service import _HOST_HEALTH_CACHE, get_host_health_ai_status

        _HOST_HEALTH_CACHE.pop(10, None)
        persisted = {
            "ok": True,
            "server_id": 10,
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "generated_at": "2026-12-14T10:00:00",
            "cached": False,
            "analysis": {"summary": "Host is healthy.", "root_causes": [], "impacts": [], "solutions": []},
        }
        extras = SimpleNamespace(
            server_id=10,
            ai_health_status="ready",
            ai_health_error=None,
            ai_health_analyzed_at=datetime.now(timezone.utc),
            ai_health_analysis=json.dumps(persisted),
        )
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = extras
        viewer = SimpleNamespace(id=55, is_viewer=True, can_access_server=lambda sid: True)
        res = get_host_health_ai_status(db, 10, viewer)
        self.assertTrue(res["ok"])
        self.assertEqual(res["ai_status"], "ready")
        self.assertEqual(res["analysis_payload"]["analysis"]["summary"], "Host is healthy.")

    @patch("services.ai_advisor_service._call_provider_text")
    @patch("services.ai_advisor_service._load_persisted_briefing_record")
    @patch("services.ai_advisor_service.build_assets_briefing_context")
    @patch("services.ai_advisor_service.SessionLocal")
    def test_run_auto_assets_briefing_skips_when_fingerprint_unchanged(
        self, mock_sess_local, mock_ctx, mock_load_rec, mock_call
    ) -> None:
        from services.ai_advisor_service import _compute_briefing_fingerprint, run_auto_assets_briefing

        ctx = {
            "assets_summary": {"total": 2, "online": 2, "offline": 0, "maintenance": 0},
            "offline_hosts": [],
            "active_incidents": [],
        }
        mock_sess_local.return_value = MagicMock()
        mock_ctx.return_value = ctx
        mock_load_rec.return_value = {
            "status": "ready",
            "fingerprint": _compute_briefing_fingerprint(ctx),
            "payload": {"ok": True, "analysis": {"summary": "All systems normal."}},
        }

        run_auto_assets_briefing("all")
        mock_call.assert_not_called()

    def test_condense_log_for_ai_deduplicates_and_prioritizes_errors(self) -> None:
        from services.ai_advisor_service import _condense_log_for_ai

        repeated = "\n".join(["INFO heartbeat ok"] * 10)
        self.assertEqual(_condense_log_for_ai(repeated, max_chars=900), "INFO heartbeat ok [x10]")

        noise = "\n".join([f"INFO request {i} completed" for i in range(120)])
        raw = f"{noise}\nERROR database connection refused on port 3306\n" + "\n".join(
            [f"INFO trailing line {i} padding text for log tail" for i in range(80)]
        )
        condensed = _condense_log_for_ai(raw, max_chars=900)
        self.assertLessEqual(len(condensed), 900)
        self.assertIn("ERROR database connection refused on port 3306", condensed)
        self.assertIn("INFO trailing line 79", condensed)

    def test_condense_log_for_ai_collapses_volatile_timestamp_pid_port_spam(self) -> None:
        from services.ai_advisor_service import _condense_log_for_ai

        spam = "\n".join([
            "2026-12-17T01:08:48.066760+08:00 rj45 sshd[2218753]: Connection closed by 127.0.0.1 port 36916",
            "2026-12-17T01:08:54.095338+08:00 rj45 sshd[2218819]: Connection closed by 127.0.0.1 port 56614",
            "2026-12-17T01:08:59.284983+08:00 rj45 sshd[2218865]: Connection closed by 127.0.0.1 port 56630",
        ])
        out = _condense_log_for_ai(spam, max_chars=1000)
        self.assertEqual(
            out,
            "2026-12-17T01:08:59.284983+08:00 rj45 sshd[2218865]: Connection closed by 127.0.0.1 port 56630 [x3]",
        )

    def test_host_health_fingerprint_tracks_is_maintenance_and_extras(self) -> None:
        from services.ai_advisor_service import _compute_host_health_fingerprint

        base_ctx = {
            "host": {"is_online": True, "is_maintenance": False},
            "recent_telemetry": [{"cpu_pct": 12.0, "mem_used_pct": 41.0}],
            "active_incidents": [],
            "host_extras": {"systemd_units": [{"unit": "ssh", "active": "active"}], "listening_ports": [22]},
        }
        fp1 = _compute_host_health_fingerprint(base_ctx)
        maint_ctx = {**base_ctx, "host": {"is_online": True, "is_maintenance": True}}
        self.assertNotEqual(fp1, _compute_host_health_fingerprint(maint_ctx))
        unit_ctx = {
            **base_ctx,
            "host_extras": {"systemd_units": [{"unit": "ssh", "active": "failed"}], "listening_ports": [22]},
        }
        self.assertNotEqual(fp1, _compute_host_health_fingerprint(unit_ctx))

    @patch("services.ai_advisor_service.httpx.Client")
    def test_call_provider_text_ignores_gemini_thought_parts(self, mock_client_cls) -> None:
        from services.ai_advisor_service import _call_provider_text

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [
                        {"text": "Internal reasoning...", "thought": True},
                        {"text": '{"summary":"OK","root_causes":[],"impacts":[],"solutions":[]}'},
                    ]
                }
            }]
        }
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        out = _call_provider_text(
            provider="gemini",
            endpoint_url="https://generativelanguage.googleapis.com/v1beta",
            model="gemini-2.5-flash",
            api_key="test-key",
            system_prompt="sys",
            user_prompt="usr",
            expect_json=True,
        )
        self.assertEqual(out, '{"summary":"OK","root_causes":[],"impacts":[],"solutions":[]}')

    def test_fim_incident_extras_exclude_unrelated_firewall_and_ports(self) -> None:
        from services.ai_context_service import _select_extras_for_incident

        extras = SimpleNamespace(
            os_label="Ubuntu 24.04.5 LTS",
            kernel="7.0.14-25-pve",
            arch="x86_64",
            agent_version="0.5.1",
            security='{"failed":0,"accepted_logins":[]}',
            firewall='{"backend":"ufw","status":"inactive","rules":[]}',
            listening_ports='[{"proto":"udp","port":33046,"pname":"meshagent","is_public":true}]',
            system_logs='[{"unit":"rsyslog","message":"imklog denied"}]',
            top_procs="[]",
            systemd_units="[]",
            kernel_events="",
        )
        selected = _select_extras_for_incident("fim_anomaly:/var/www/html", extras)
        self.assertNotIn("firewall", selected)
        self.assertNotIn("listening_ports", selected)
        self.assertNotIn("security", selected)
        self.assertNotIn("system_logs", selected)
        self.assertEqual(selected["os_label"], "Ubuntu 24.04.5 LTS")

        ssh_selected = _select_extras_for_incident("ssh_bruteforce", extras)
        self.assertIn("security", ssh_selected)
        self.assertIn("system_logs", ssh_selected)
        self.assertNotIn("firewall", ssh_selected)
        self.assertNotIn("listening_ports", ssh_selected)

        fw_selected = _select_extras_for_incident("firewall_disabled", extras)
        self.assertIn("firewall", fw_selected)
        self.assertIn("listening_ports", fw_selected)

    def test_problem_context_hash_invalidates_stale_prompt_version(self) -> None:
        import hashlib
        from services.ai_advisor_service import _ANALYZE_SYSTEM_PROMPT, _problem_context_hash

        problem = SimpleNamespace(severity="info", message="FIM changed", context='{"path":"/var/www/html"}')
        legacy_hash = hashlib.sha256(b"info|FIM changed|{\"path\":\"/var/www/html\"}").hexdigest()[:16]
        self.assertNotEqual(_problem_context_hash(problem), legacy_hash)
        self.assertIn("NEVER drift into unrelated services", _ANALYZE_SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
