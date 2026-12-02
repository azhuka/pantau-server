"""Authenticated end-to-end browser test via Moli CDP against live Pantau Server."""

import asyncio
import json
import os
import subprocess
import time
import urllib.request
import websockets
from sqlalchemy import create_engine, text

from config import settings
from core.security import create_access_token


def get_test_token() -> str:
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT username, role FROM users WHERE is_active=1 AND role='master_admin' LIMIT 1")
        ).fetchone()
        if not row:
            row = conn.execute(text("SELECT username, role FROM users WHERE is_active=1 LIMIT 1")).fetchone()
    return create_access_token({"sub": row[0], "role": row[1]})


async def run_e2e(cdp_port: int, base_url: str, token: str) -> None:
    targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=5).read().decode())
    if not targets:
        targets = [json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/new?about:blank", timeout=5).read().decode())]
    ws_url = targets[0]["webSocketDebuggerUrl"]

    exceptions: list[str] = []
    http_errors: list[str] = []
    msg_id = 0

    async with websockets.connect(ws_url, max_size=8 * 1024 * 1024) as ws:
        pending: dict[int, asyncio.Future] = {}

        async def reader():
            async for raw in ws:
                msg = json.loads(raw)
                if "id" in msg and msg["id"] in pending:
                    pending.pop(msg["id"]).set_result(msg)
                elif msg.get("method") == "Runtime.exceptionThrown":
                    desc = msg.get("params", {}).get("exceptionDetails", {}).get("text", "Exception")
                    exceptions.append(desc)
                elif msg.get("method") == "Network.responseReceived":
                    resp = msg.get("params", {}).get("response", {})
                    st = resp.get("status", 0)
                    if st >= 500:
                        http_errors.append(f"{st} {resp.get('url')}")

        reader_task = asyncio.create_task(reader())

        async def cdp(method: str, params: dict | None = None):
            nonlocal msg_id
            msg_id += 1
            cid = msg_id
            fut = asyncio.get_running_loop().create_future()
            pending[cid] = fut
            await ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
            res = await asyncio.wait_for(fut, timeout=10)
            if "error" in res:
                raise RuntimeError(f"CDP {method} error: {res['error']}")
            return res.get("result", {})

        async def eval_js(expr: str):
            res = await cdp("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
            return res.get("result", {}).get("value")

        await cdp("Runtime.enable")
        await cdp("Page.enable")
        await cdp("Network.enable")
        await cdp(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": f"localStorage.setItem('pantau_token', {json.dumps(token)});"},
        )

        # 1. Navigate to Dashboard and wait for authenticated NOC shell
        await cdp("Page.navigate", {"url": f"{base_url}/"})
        for _ in range(30):
            await asyncio.sleep(0.3)
            txt = await eval_js("document.body ? document.body.innerText : ''")
            if txt and "PANTAU NOC CONTROL" in txt:
                break
        else:
            raise AssertionError("Dashboard did not render PANTAU NOC CONTROL after auth")
        print("[PASS] Authenticated Dashboard rendered")

        # 2. Navigate across all 5 SPA routes via actual Navbar button clicks
        for nav_label, expected_path, marker in [
            ("incident", "/incidents", "INCIDENT"),
            ("asset", "/assets", "SERVER"),
            ("audit", "/audit", "AUDIT"),
            ("setting", "/settings", "USER"),
        ]:
            clicked_nav = await eval_js(f"""
                (() => {{
                  const btn = Array.from(document.querySelectorAll('header button, nav button')).find(b => b.textContent && b.textContent.toLowerCase().includes({json.dumps(nav_label)}));
                  if (!btn) return false;
                  btn.click();
                  return true;
                }})()
            """)
            assert clicked_nav, f"Navbar button '{nav_label}' not found"
            for _ in range(25):
                await asyncio.sleep(0.25)
                path = await eval_js("window.location.pathname")
                txt = await eval_js("document.body ? document.body.textContent.toUpperCase() : ''")
                if path == expected_path and txt and marker in txt:
                    break
            else:
                raise AssertionError(f"Route {expected_path} missing marker '{marker}'; path={path}")
            print(f"[PASS] Clicked '{nav_label}' -> {expected_path} rendered ({marker})")

        # 3. Return to Dashboard via Navbar, open ServerWorkspaceModal by clicking a server row
        await eval_js("""
            (() => {
              const btn = Array.from(document.querySelectorAll('header button, nav button')).find(b => b.textContent && b.textContent.toLowerCase().includes('dashboard'));
              if (btn) btn.click();
            })()
        """)
        await asyncio.sleep(0.8)
        clicked = await eval_js("""
            (() => {
              const tables = Array.from(document.querySelectorAll('table'));
              const assetTable = tables.find(t => t.querySelector('thead')?.textContent?.toUpperCase().includes('CPU'));
              const row = assetTable ? assetTable.querySelector('tbody tr') : null;
              if (!row) return false;
              row.click();
              return true;
            })()
        """)
        assert clicked, "No clickable server row found in DashboardAssetsTable"
        opened_rep = False
        for _ in range(25):
            await asyncio.sleep(0.25)
            opened_rep = await eval_js("""
                (() => {
                  const btn = document.querySelector('button[aria-label="Download Server Report"]');
                  if (!btn) return false;
                  return true;
                })()
            """)
            if opened_rep:
                break
        assert opened_rep, f"ServerWorkspaceModal did not render Download Server Report button; exceptions={exceptions}"
        print("[PASS] ServerWorkspaceModal opened from Dashboard asset row click")

        # 4. Open Server Report modal and toggle both modes
        await eval_js("document.querySelector('button[aria-label=\"Download Server Report\"]')?.click()")
        for _ in range(25):
            await asyncio.sleep(0.25)
            rep_txt = await eval_js("document.body ? document.body.textContent : ''")
            if rep_txt and "Host & System Report" in rep_txt and "Incident History Report" in rep_txt:
                break
        else:
            raise AssertionError("Server Report modal mode buttons did not appear")

        await eval_js("""
            (() => {
              const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Incident History Report'));
              if (btn) btn.click();
            })()
        """)
        for _ in range(20):
            await asyncio.sleep(0.25)
            inc_txt = await eval_js("document.body ? document.body.textContent : ''")
            if inc_txt and "All Recorded Incidents" in inc_txt:
                break
        else:
            raise AssertionError("Incident History Report table did not render")
        print("[PASS] Server Report modal rendered both Host & System Report and Incident History Report")

        reader_task.cancel()

    assert not exceptions, f"Browser JS exceptions: {exceptions}"
    assert not http_errors, f"Browser HTTP 5xx errors: {http_errors}"
    print("[OK] Browser E2E passed with 0 JS exceptions and 0 HTTP 5xx errors.")


def main() -> None:
    moli_bin = os.path.expanduser("~/.local/bin/moli")
    cdp_port = 19222
    proc = subprocess.Popen(
        [moli_bin, "serve", "--host", "127.0.0.1", "--port", str(cdp_port), "--layout"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(30):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/version", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        token = get_test_token()
        asyncio.run(run_e2e(cdp_port, "http://127.0.0.1:8400", token))
    finally:
        proc.terminate()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
