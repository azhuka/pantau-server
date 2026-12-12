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
            tier=1,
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
            tier=1,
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
