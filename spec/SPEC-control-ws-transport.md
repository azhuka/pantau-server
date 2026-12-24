# Spec: Persistent Control WebSocket Transport (`control-ws-transport`) — V1

Status: implemented
Capability Map: [capability-map.md](capability-map.md) (`control-ws-transport`)

## Assumptions
1. **Incremental Hardening (No Total Rebuild):** Existing Vue 3 presentation layer, FastAPI RBAC/triage/telemetry domain services, and Go Agent non-root sudo wrapper execution (`/usr/local/sbin/pantau-{file,shell}`) remain intact.
2. **Scoped Transport Replacement:** Only **Remote File Manager** and **Web Terminal PTY** control traffic between `agent-go` and `server` moves to a persistent WebSocket (`/api/agent/control/ws`). Telemetry (`POST /api/report`), RPC commands (`/api/commands`), and log streaming (`/api/logs/pending`) remain untouched in V1.
3. **Legacy Agent Fallback:** Existing HTTP long-polling endpoints (`/api/agent/file-requests`, `/api/agent/terminal-requests`) remain temporarily active as a fallback when no active WebSocket control tunnel is registered for a `server_id`, so hosts running pre-OTA agents do not break during rollout.
4. **Go Agent Dependency:** `agent-go/go.mod` (`go 1.27.5`, `CGO_ENABLED=0`) may add a lightweight, pure-Go WebSocket client library (`github.com/coder/websocket` or `golang.org/x/net/websocket` / `gorilla/websocket`) while preserving single-static-binary compilation.

---

## 1. Objective
Eliminate dropped sessions, *stale/out-of-order state*, and long-polling latency spikes in **Web Terminal** and **Remote File Manager** by replacing HTTP long-polling between Go Agent and FastAPI with a **single persistent, multiplexed WebSocket control connection** (`/api/agent/control/ws`):
- FastAPI authenticates the agent via `X-API-Key` header on WebSocket handshake (`Server.api_key`, `is_active == 1`).
- One persistent WebSocket connection per `server_id` multiplexes:
  - **File Manager RPC frames:** `file_req` (server → agent) and `file_res` (agent → server) correlated by `req_id`.
  - **Terminal PTY frames:** `term_open`, `term_stdin`, `term_resize`, `term_close` (server → agent) and `term_stdout`, `term_closed` (agent → server) correlated by `session_id`.
  - **Liveness frames:** `ping` / `pong` heartbeat to detect half-open TCP/Cloudflare Tunnel drops quickly.
- Both `FileManagerDispatcher` (`server/services/file_manager_service.py`) and `TerminalBridgeDispatcher` (`server/services/terminal_bridge_service.py`) route to the active agent WebSocket when connected, and cleanly fail fast (or clean up orphaned PTYs) on disconnect.

---

## 2. Tech Stack
- **Backend (`server/`):** Python 3.10+, FastAPI WebSocket (`starlette.websockets.WebSocket`), `asyncio`, SQLAlchemy 2.0.
- **Agent (`agent-go/`):** Go 1.27.5 (`CGO_ENABLED=0`), `github.com/creack/pty`, `golang.org/x/sys`, pure-Go WebSocket client.
- **Frontend (`frontend/`):** Unchanged in this module (browser-to-FastAPI WebSocket `/api/servers/{sid}/terminal/ws` and `/api/servers/{sid}/files/*` HTTP endpoints keep their existing contracts).

---

## 3. Commands
- **Backend syntax check:** `/home/bos/pantau-server/env/bin/python3 -m compileall -q /home/bos/pantau-server/server`
- **Go Agent vet & unit tests:** `cd /home/bos/pantau-server/agent-go && go vet ./... && go test -count=1 ./...`
- **Go Agent static build:** `cd /home/bos/pantau-server/agent-go && CGO_ENABLED=0 go build -o pantau-agent ./cmd/pantau-agent`
- **CI runner:** `/home/bos/pantau-server/env/bin/python3 /home/bos/pantau-server/tools/run_ci.py`

---

## 4. Project Structure
- `server/routers/api_agent.py` — Add `GET/WS /api/agent/control/ws` endpoint; keep existing long-polling endpoints as fallback when agent has no active WS.
- `server/services/agent_control_hub.py` (new) — Thread/async-safe registry mapping `server_id → AgentControlConn`, outbound send queue, heartbeat tracking, and clean teardown on disconnect.
- `server/services/file_manager_service.py` — Update `FileManagerDispatcher` to dispatch via `agent_control_hub` when connected, falling back to `_pending` queue otherwise.
- `server/services/terminal_bridge_service.py` — Update `TerminalBridgeDispatcher` to push `term_open`/`term_stdin`/`term_resize`/`term_close` over `agent_control_hub` when connected, falling back to long-poll queues otherwise.
- `agent-go/internal/controlws/` (new) — Persistent WebSocket client with `X-API-Key` auth, `wss://`/`ws://` URL derivation from `MONITOR_SERVER_URL`, exponential backoff reconnect (1s → 30s), ping/pong watchdog, and bounded send channel.
- `agent-go/internal/filemgr/` & `agent-go/internal/interactive/` — Expose non-blocking handlers wired into `controlws` dispatcher (preserving `hasBlockedPath` and `pantau-file`/`pantau-shell` execution).
- `agent-go/cmd/pantau-agent/main.go` — Launch `controlws` loop instead of separate `filemgr.RunLoop` + `interactive.RunTerminalWorkerLoop` (or gate via config/fallback).

---

## 5. Code Style
- **Backend:** Thin router, domain logic in `services/`, explicit `try/except WebSocketDisconnect`, structured `logger` warnings (never bare `except: pass`), UTC timestamps via `core.time_utils.utcnow()`.
- **Go Agent:** Context-driven goroutine shutdown (`ctx.Done()`), bounded channels, `sync.Mutex`/`sync.RWMutex` for active PTY session map, no leaked goroutines or orphan child processes on WS disconnect.
- **Example frame envelope (JSON):**
  ```json
  {"type": "file_req", "id": "req_abc123", "action": "ls", "params": {"path": "/var/log"}}
  ```

---

## 6. Testing Strategy
- Go unit tests in `agent-go/internal/controlws/` using `net/http/httptest` mock WebSocket server to verify handshake auth, reconnect backoff, file op dispatch, and PTY session cleanup on disconnect.
- Python unit/integration tests using FastAPI `TestClient` (`websocket_connect`) to verify:
  - Agent WS auth (`401`/close on invalid `X-API-Key`, success on valid key).
  - File Manager `dispatch()` routing over WS and returning `file_res` without hitting 25s long-poll.
  - Terminal `term_open` / `term_stdin` / `term_stdout` / `term_resize` / `term_close` round-trip over WS.
  - Fallback behavior when no agent WS is connected.

---

## 7. Boundaries
- **Always:**
  - Preserve RBAC (`check_server_access`, `can_terminal`, `can_file_manager`), step-up lease checks, Audit Trail logging, and `hasBlockedPath` / `PROTECTED_SYSTEM_PATHS` guardrails.
  - Cleanly close all active PTY sessions and fail pending file-manager futures immediately when the agent WebSocket disconnects.
  - Keep `CGO_ENABLED=0` static build working for `pantau-agent`.
- **Ask first:**
  - Removing legacy HTTP long-polling fallback endpoints in `api_agent.py`.
  - Changing telemetry (`POST /api/report`), command (`/api/commands`), or log (`/api/logs/pending`) transport.
- **Never:**
  - Log `X-API-Key` tokens, user passwords, or terminal stdin/file contents in plaintext logs.
  - Break existing browser-to-FastAPI endpoints (`/api/servers/{sid}/terminal/ws` and `/api/servers/{sid}/files/*`).

---

## 8. Success Criteria
1. `pantau-agent` maintains a single persistent WebSocket connection to `/api/agent/control/ws` using `X-API-Key`, automatically reconnecting with exponential backoff (1s–30s) if dropped.
2. File Manager operations (`ls`, `stat`, `read`, `write`, `mkdir`, `rm`, `mv`, `chmod`) execute over the persistent WS with sub-second dispatch latency when WS is connected, and return deterministic errors (no 25s hang) if the agent disconnects mid-flight.
3. Terminal PTY sessions (`open`, `stdin`, `stdout`, `resize`, `close`) stream bidirectionally over the persistent WS without HTTP polling race conditions, and orphan PTY processes are terminated when the WS closes or `term_close` is received.
4. Legacy agents without WS support still function via the existing HTTP long-poll fallback.
5. `go vet ./...`, `go test -count=1 ./...`, `CGO_ENABLED=0 go build`, `compileall`, and `tools/run_ci.py` all pass.

---

## 9. Out of Scope (Deferred)
- Moving telemetry (`POST /api/report`), `/api/commands`, or `/api/logs/pending` onto WebSocket (V2).
- gRPC transport replacement (WebSocket over standard HTTP/HTTPS + Cloudflare Tunnel is chosen for zero-config proxy compatibility).
- Removing legacy HTTP long-poll endpoints (deferred until fleet OTA rollout completes).
