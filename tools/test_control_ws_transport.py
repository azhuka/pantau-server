#!/usr/bin/env python3
"""Integration tests for persistent WebSocket control transport (File Manager & Terminal PTY)."""

import asyncio
import json
import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from routers import api_agent, terminal  # noqa: E402
from services.agent_control_hub import agent_control_hub  # noqa: E402
from services.file_manager_service import file_dispatcher  # noqa: E402
from services.terminal_bridge_service import term_dispatcher  # noqa: E402


def _build_test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(api_agent.router)
    app.include_router(terminal.router)
    return app


class ControlWsTransportTestCase(unittest.TestCase):
    def test_invalid_api_key_rejected(self):
        app = _build_test_app()
        with patch("routers.api_agent._get_cached_server_id", return_value=None):
            client = TestClient(app)
            with self.assertRaises(Exception):
                with client.websocket_connect("/api/agent/control/ws", headers={"X-Api-Key": "bad-key"}):
                    pass

    def test_file_manager_dispatch_over_ws_and_disconnect_fail_fast(self):
        app = _build_test_app()
        with patch("routers.api_agent._get_cached_server_id", return_value=42):
            client = TestClient(app)
            with client.websocket_connect("/api/agent/control/ws", headers={"X-Api-Key": "valid-key"}) as ws:
                # Wait briefly for hub registration
                for _ in range(20):
                    if agent_control_hub.is_connected(42):
                        break
                    time.sleep(0.02)
                self.assertTrue(agent_control_hub.is_connected(42))

                result_holder: dict = {}

                def run_dispatch():
                    loop = asyncio.new_event_loop()
                    try:
                        res = loop.run_until_complete(
                            file_dispatcher.dispatch(42, "ls", {"path": "/var/log"}, timeout=3.0)
                        )
                        result_holder["res"] = res
                    finally:
                        loop.close()

                t = threading.Thread(target=run_dispatch)
                t.start()

                frame = json.loads(ws.receive_text())
                self.assertEqual(frame["type"], "file_req")
                self.assertEqual(frame["action"], "ls")
                ws.send_text(json.dumps({
                    "type": "file_res",
                    "id": frame["id"],
                    "result": {"ok": True, "path": "/var/log", "items": []},
                }))
                t.join(timeout=2.0)
                self.assertEqual(result_holder.get("res", {}).get("ok"), True)

                # Now test fail-fast on agent disconnect
                fail_holder: dict = {}

                def run_failing_dispatch():
                    loop = asyncio.new_event_loop()
                    try:
                        res = loop.run_until_complete(
                            file_dispatcher.dispatch(42, "ls", {"path": "/etc"}, timeout=10.0)
                        )
                        fail_holder["res"] = res
                    finally:
                        loop.close()

                t2 = threading.Thread(target=run_failing_dispatch)
                t2.start()
                _ = json.loads(ws.receive_text())
                ws.close()
                t2.join(timeout=2.0)
                self.assertFalse(fail_holder.get("res", {}).get("ok", True))
                self.assertIn("disconnected", fail_holder.get("res", {}).get("error", "").lower())

    def test_terminal_pty_round_trip_over_agent_ws(self):
        app = _build_test_app()
        fake_meta = {"user_id": 7, "username": "op1", "hostname": "node-1", "ip": "10.0.0.5"}
        with (
            patch("routers.api_agent._get_cached_server_id", return_value=77),
            patch("routers.terminal.authorize_ws_terminal_session", return_value=(fake_meta, None, 0)),
            patch("routers.terminal.is_terminal_unlocked", return_value=True),
            patch("routers.terminal.record_terminal_disconnect"),
        ):
            client = TestClient(app)
            with client.websocket_connect("/api/agent/control/ws", headers={"X-Api-Key": "valid-key"}) as agent_ws:
                with client.websocket_connect("/ws/servers/77/terminal") as browser_ws:
                    welcome = json.loads(browser_ws.receive_text())
                    self.assertEqual(welcome["type"], "stdout")

                    open_frame = json.loads(agent_ws.receive_text())
                    self.assertEqual(open_frame["type"], "term_open")
                    sess_id = open_frame["session_id"]

                    browser_ws.send_text(json.dumps({"type": "input", "data": "whoami\n"}))
                    stdin_frame = json.loads(agent_ws.receive_text())
                    self.assertEqual(stdin_frame["type"], "term_stdin")
                    self.assertEqual(stdin_frame["session_id"], sess_id)
                    self.assertEqual(stdin_frame["msg"]["data"], "whoami\n")

                    agent_ws.send_text(json.dumps({
                        "type": "term_stdout",
                        "session_id": sess_id,
                        "chunk": "operator\r\n",
                        "busy": False,
                    }))
                    out_msg = json.loads(browser_ws.receive_text())
                    self.assertEqual(out_msg["type"], "stdout")
                    self.assertEqual(out_msg["data"], "operator\r\n")

                    browser_ws.send_text(json.dumps({"type": "close"}))
                    close_frame = json.loads(agent_ws.receive_text())
                    self.assertEqual(close_frame["type"], "term_close")
                    self.assertEqual(close_frame["session_id"], sess_id)

    def test_legacy_file_fallback_when_ws_not_connected(self):
        self.assertFalse(agent_control_hub.is_connected(999))
        loop = asyncio.new_event_loop()
        try:
            async def check():
                task = asyncio.create_task(file_dispatcher.dispatch(999, "ls", {"path": "/tmp"}, timeout=2.0))
                await asyncio.sleep(0.05)
                reqs = await file_dispatcher.pop_pending(999)
                self.assertEqual(len(reqs), 1)
                file_dispatcher.resolve(reqs[0]["id"], {"ok": True, "items": []}, server_id=999)
                res = await task
                self.assertTrue(res["ok"])
            loop.run_until_complete(check())
        finally:
            loop.close()


if __name__ == "__main__":
    unittest.main()
