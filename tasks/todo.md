# Tasks: Control Plane Hardening

- [x] `control-ws-transport` (Backend): Create `server/services/agent_control_hub.py` and wire into `file_manager_service.py`, `terminal_bridge_service.py`, `routers/api_agent.py`, `routers/terminal.py`.
- [x] `control-ws-transport` (Go Agent): Add `BaseURL`/`APIKey` getters, export `filemgr.ExecuteRequest`, extract `interactive.StartPTYSession`, implement `agent-go/internal/controlws`, wire in `main.go`.
- [x] `frontend-strict-ts-control`: Migrate `useWorkspaceTerminal.js`, `useFileManagerOps.js`, `useWorkspaceActions.js` to strict `.ts` and pass `vue-tsc --noEmit` + `vite build`.
- [x] `control-integration-tests`: Add Go, Python, and Vitest integration tests for control flows and wire into `tools/run_ci.py`.
