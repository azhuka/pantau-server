# Implementation Plan: Control Plane Hardening (Incremental)

Spec: [capability-map.md](../spec/capability-map.md) | [SPEC-control-ws-transport.md](../spec/SPEC-control-ws-transport.md)

## Phase 1: `control-ws-transport` (Persistent WebSocket Control Tunnel)
1. **Backend Hub (`server/services/agent_control_hub.py`):**
   - Implement `AgentControlConn` and `AgentControlHub` (`register`, `unregister`, `is_connected`, `send_frame`).
   - Ensure disconnect teardown immediately fails in-flight file manager futures and notifies/detaches active terminal sessions.
2. **Backend Dispatchers & Routers:**
   - Update `FileManagerDispatcher` (`server/services/file_manager_service.py`) to dispatch via `agent_control_hub` when connected, falling back to `_pending` long-poll otherwise.
   - Update `TerminalBridgeDispatcher` (`server/services/terminal_bridge_service.py`) and `server/routers/terminal.py` to push `term_open`, `term_stdin`, `term_resize`, `term_close` via `agent_control_hub` when connected, and handle `term_stdout` / `term_closed` from the hub.
   - Add `@router.websocket("/api/agent/control/ws")` in `server/routers/api_agent.py` with `X-Api-Key` auth, reader/writer tasks, and 20s ping/pong keepalive.
3. **Go Agent Control WS (`agent-go/internal/controlws/`):**
   - Expose `httpclient.Client.BaseURL()` and `httpclient.Client.APIKey()`.
   - Export `filemgr.ExecuteRequest(action, params)` (preserving `hasBlockedPath`).
   - Refactor `interactive/pty_terminal.go` to expose a transport-agnostic `StartPTYSession` / `PTYSession` (`WriteInput`, `Resize`, `Close`, stdout/exit callbacks) shared by both `controlws` and legacy `RunTerminalWorkerLoop`.
   - Implement `controlws.RunLoop` using `github.com/coder/websocket` with `16 MiB` read limit, exponential backoff reconnect (1s–30s), ping/pong watchdog, and clean PTY teardown on disconnect.
   - Wire `controlws.RunLoop` in `agent-go/cmd/pantau-agent/main.go`.

## Phase 2: `frontend-strict-ts-control`
1. Migrate `useWorkspaceTerminal.js` → `.ts`, `useFileManagerOps.js` → `.ts`, `useWorkspaceActions.js` → `.ts` with strict TypeScript interfaces.
2. Verify `vue-tsc --noEmit` and `npm run build` pass with zero errors.

## Phase 3: `control-integration-tests`
1. Add backend WS integration tests (`tools/test_control_ws_transport.py`) using FastAPI `TestClient`.
2. Add Go `controlws` tests (`agent-go/internal/controlws/controlws_test.go`) using `httptest`.
3. Add Vitest tests for the migrated TypeScript composables (`frontend/src/utils/__tests__/`).
4. Wire new tests into `tools/run_ci.py` and run full CI verification.
